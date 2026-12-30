module tb;
    reg clk = 0;
    always #5 clk = ~clk;          // posedge at 5, 15, ...

    reg        rst_n;
    reg        vld_in;
    reg  [7:0] A, B;
    wire [15:0] lcm_r, lcm_d;
    wire [7:0]  mcd_r, mcd_d;
    wire        vld_r, vld_d;

    RefModule good1 (.clk(clk), .rst_n(rst_n), .A(A), .B(B), .vld_in(vld_in),
                     .lcm_out(lcm_r), .mcd_out(mcd_r), .vld_out(vld_r));
    TopModule top_module1 (.clk(clk), .rst_n(rst_n), .A(A), .B(B), .vld_in(vld_in),
                     .lcm_out(lcm_d), .mcd_out(mcd_d), .vld_out(vld_d));

    integer errors = 0, samples = 0, shown = 0;

    task automatic err(input integer code, input integer a1, input integer a2);
        begin
            errors = errors + 1;
            if (shown < 12) begin
                shown = shown + 1;
                $display("MISMATCH t=%0t code=%0d A=%0d B=%0d info=%0d,%0d", $time, code, A, B, a1, a2);
            end
        end
    endtask

    function automatic integer steps(input integer a, input integer b);
        integer x, y, n;
        begin
            x = a; y = b; n = 0;
            while (x != y) begin
                if (x > y) x = x - y; else y = y - x;
                n = n + 1;
            end
            steps = n;
        end
    endfunction

    // ---- primitive cycle helpers; all start and end at P+3 ----
    // one idle cycle: garbage on A/B (not valid without vld_in), vld_in=0; dut vld_out must be 0 (A and B samples)
    task automatic idle_cyc(input chk);
        begin
            vld_in = 0; A = $urandom; B = $urandom;
            #5;
            if (chk) begin samples = samples + 1; if (vld_d !== 1'b0) err(1, vld_d, 0); end
            @(posedge clk); #2;
            if (chk) begin samples = samples + 1; if (vld_d !== 1'b0) err(2, vld_d, 0); end
            #1;
        end
    endtask

    task automatic idle_n(input integer n);
        integer i;
        begin for (i = 0; i < n; i = i + 1) idle_cyc(1); end
    endtask

    // reset for n edges (reset asserted at P+3, released at P+3). Not compared while the reset is asserted
    // (prompt does not say sync/async), only the state after the held edge(s).
    task automatic do_reset(input integer n);
        integer i;
        begin
            rst_n = 0; vld_in = 0; A = $urandom; B = $urandom;
            for (i = 0; i < n; i = i + 1) begin
                #5;
                @(posedge clk); #2;
                samples = samples + 1;
                if (vld_d !== 1'b0) err(3, vld_d, 0);
                #1;
            end
            rst_n = 1;
        end
    endtask

    // one complete request; leaves the testbench 2 idle cycles after the latest allowed pulse
    integer ref_first, ref_cnt, dut_first, dut_cnt, idx;
    reg [15:0] ref_lcm, dut_lcm; reg [7:0] ref_mcd, dut_mcd;
    reg vdA;
    task automatic req(input [7:0] a, input [7:0] b);
        reg stop;
        begin
            ref_first = -1; ref_cnt = 0; dut_first = -1; dut_cnt = 0; idx = 0; stop = 0;
            ref_lcm = 0; ref_mcd = 0; dut_lcm = 0; dut_mcd = 0;
            A = a; B = b; vld_in = 1;           // applied at P+3, sampled by e0
            #5;
            samples = samples + 1; if (vld_d !== 1'b0) err(4, vld_d, 0);
            @(posedge clk); #2;                 // sample A of index 0
            while (!stop) begin
                samples = samples + 1;
                if (vld_r === 1'b1) begin
                    if (ref_first < 0) ref_first = idx;
                    ref_cnt = ref_cnt + 1; ref_lcm = lcm_r; ref_mcd = mcd_r;
                end
                if (vld_d !== 1'b0 && vld_d !== 1'b1) err(5, idx, 0);
                vdA = vld_d;
                if (vld_d === 1'b1) begin
                    if (dut_first < 0) begin dut_first = idx; dut_lcm = lcm_d; dut_mcd = mcd_d; end
                    dut_cnt = dut_cnt + 1;
                end
                #1;                              // P+3
                vld_in = 0; A = $urandom; B = $urandom;
                #5;                              // P+8: the registered pulse must not move with the inputs
                samples = samples + 1;
                if (vld_d !== vdA) err(6, idx, 0);
                if (dut_first == idx && ((lcm_d !== dut_lcm) || (mcd_d !== dut_mcd))) err(7, idx, 0);
                if (ref_first >= 0 && idx >= ref_first + 3) stop = 1;
                if (idx > 700) stop = 1;
                @(posedge clk); #2;
                idx = idx + 1;
            end
            #1;                                   // P+3
            samples = samples + 3;
            if (ref_cnt != 1) err(10, ref_cnt, ref_first);                       // testbench sanity
            if (dut_cnt != 1) err(11, dut_cnt, dut_first);                       // exactly one 1-cycle pulse
            if (dut_first < ref_first - 1 || dut_first > ref_first + 1) err(12, dut_first, ref_first);  // latency window +-1
            if (dut_lcm !== ref_lcm) err(13, dut_lcm, ref_lcm);
            if (dut_mcd !== ref_mcd) err(14, dut_mcd, ref_mcd);
        end
    endtask

    // request aborted by a reset after k edges; afterwards nothing may come out
    task automatic abort_req(input [7:0] a, input [7:0] b, input integer k, input integer rlen);
        integer j, total;
        begin
            A = a; B = b; vld_in = 1;
            #5; @(posedge clk); #2;               // index 0
            #1;
            vld_in = 0;
            for (j = 0; j < k; j = j + 1) begin
                A = $urandom; B = $urandom;
                #5; samples = samples + 1; if (vld_d !== 1'b0) err(20, j, 0);
                @(posedge clk); #2;
                samples = samples + 1; if (vld_d !== 1'b0) err(21, j, 0);
                #1;
            end
            do_reset(rlen);
            total = steps(a, b) + 8;
            for (j = 0; j < total; j = j + 1) idle_cyc(1);
        end
    endtask

    integer i, j, x, y, n;
    initial begin
        rst_n = 0; vld_in = 0; A = 0; B = 0;
        @(posedge clk); #2;
        samples = samples + 1; if (vld_d !== 1'b0) err(30, vld_d, 0);
        #1;
        do_reset(2);
        idle_n(3);

        // directed
        req(8'd12, 8'd18);  idle_n(2);
        req(8'd1, 8'd1);    idle_n(2);
        req(8'd7, 8'd7);    idle_n(1);
        req(8'd255, 8'd255);
        req(8'd255, 8'd1);  idle_n(2);
        req(8'd1, 8'd255);
        req(8'd254, 8'd255);
        req(8'd255, 8'd254);
        req(8'd128, 8'd64);
        req(8'd64, 8'd128);
        req(8'd251, 8'd241);  // primes
        req(8'd250, 8'd150);
        req(8'd17, 8'd34);
        req(8'd34, 8'd17);
        req(8'd100, 8'd75);
        req(8'd2, 8'd3);
        req(8'd3, 8'd2);

        // all pairs up to 36 (gcd of equal numbers, multiples, coprime ...)
        for (x = 1; x <= 36; x = x + 1)
            for (y = 1; y <= 36; y = y + 1) begin
                req(x, y);
                case (($urandom) % 4) 0: idle_n(0); 1: idle_n(1); 2: idle_n(2); 3: idle_n(4); endcase
            end

        // random pairs, various gaps
        for (i = 0; i < 2500; i = i + 1) begin
            case ($urandom % 4)
                0: begin x = 1 + $urandom % 255; y = 1 + $urandom % 255; end
                1: begin x = 1 + $urandom % 255; y = 1 + $urandom % 16; end
                2: begin x = 1 + $urandom % 16;  y = 1 + $urandom % 255; end
                3: begin n = 1 + $urandom % 15; x = n * (1 + $urandom % (255 / n)); y = n * (1 + $urandom % (255 / n)); end
            endcase
            req(x, y);
            idle_n($urandom % 5);
        end

        // reset between requests, and in the middle of a calculation
        do_reset(1); idle_n(3); req(8'd36, 8'd48);
        for (i = 0; i < 60; i = i + 1) begin
            x = 1 + $urandom % 255; y = 1 + $urandom % 255;
            n = steps(x, y);
            if (n > 40) n = 40;
            abort_req(x, y, $urandom % (n + 1), 1 + $urandom % 3);
            idle_n(2);
            req(x, y);                       // works again after the abort
            idle_n(1);
        end
        abort_req(8'd255, 8'd1, 100, 1);
        idle_n(2);
        req(8'd255, 8'd1);
        abort_req(8'd9, 8'd9, 0, 1);
        idle_n(3);
        req(8'd9, 8'd6);
        idle_n(5);
        #1 $finish;
    end

    final begin
        $display("Hint: Total mismatched samples is %0d out of %0d samples", errors, samples);
        $display("Simulation finished at %0d", $time);
        $display("Mismatches: %0d in %0d samples", errors, samples);
    end

    initial begin
        #200000000;
        $display("TIMEOUT");
        $finish;
    end
endmodule
