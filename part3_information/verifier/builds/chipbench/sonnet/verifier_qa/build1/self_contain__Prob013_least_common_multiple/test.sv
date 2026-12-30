// Testbench for self_contain__Prob013_least_common_multiple
module tb;
    // clock: period 100, posedge at 50+100k
    reg clk = 0;
    always #50 clk = ~clk;

    reg  rst_n;
    reg  [7:0] A;
    reg  [7:0] B;
    reg  vld_in;
    wire [15:0] lcm_out_ref, lcm_out_dut;
    wire [7:0] mcd_out_ref, mcd_out_dut;
    wire vld_out_ref, vld_out_dut;

    RefModule ref_i (.clk(clk), .rst_n(rst_n), .A(A), .B(B), .vld_in(vld_in), .lcm_out(lcm_out_ref), .mcd_out(mcd_out_ref), .vld_out(vld_out_ref));
    TopModule dut_i (.clk(clk), .rst_n(rst_n), .A(A), .B(B), .vld_in(vld_in), .lcm_out(lcm_out_dut), .mcd_out(mcd_out_dut), .vld_out(vld_out_dut));

    integer errors  = 0;
    integer samples = 0;

    // bit i is compared when care[i]=1 and the reference bit is not X (an X in the reference matches anything);
    // a Z in the reference must be matched by Z.
    function automatic bit differs(input integer n, input [255:0] r, input [255:0] d, input [255:0] c);
        integer i;
        begin
            differs = 0;
            for (i = 0; i < n; i = i + 1)
                if (c[i] && r[i] !== 1'bx && r[i] !== d[i]) differs = 1;
        end
    endfunction

    task automatic check;
        reg bad;
        begin
            samples = samples + 1;
            bad = 0;
            if (differs(16, lcm_out_ref, lcm_out_dut, {16{vld_out_ref}})) bad = 1;
            if (differs(8, mcd_out_ref, mcd_out_dut, {8{vld_out_ref}})) bad = 1;
            if (differs(1, vld_out_ref, vld_out_dut, {256{1'b1}})) bad = 1;
            if (bad) begin
                errors = errors + 1;
                if (errors <= 10) begin
                    $display("MISMATCH t=%0t in: rst_n=%h A=%h B=%h vld_in=%h | lcm_out ref=%h dut=%h mcd_out ref=%h dut=%h vld_out ref=%h dut=%h", $time, rst_n, A, B, vld_in, lcm_out_ref, lcm_out_dut, mcd_out_ref, mcd_out_dut, vld_out_ref, vld_out_dut);
                end
            end
        end
    endtask

    // Sampling points per clock cycle (posedge at 50+100k): 20 after posedge, 20 after negedge, 10 before posedge.
    initial begin
        #40 check;
        forever begin
            #30 check;
            #50 check;
            #20 check;
        end
    end

    // advance to the next clock edge + 10: synchronous inputs change here
    task automatic tick;
        begin
            @(posedge clk);
            #10;
        end
    endtask

    // asynchronous reset pulse: call right after tick (posedge+10); asserts at posedge+40, releases `hold` later
    task automatic arst(input integer hold);
        begin
            #30; rst_n = 0;
            #hold; rst_n = 1;
        end
    endtask
    function automatic integer pick_hold(input integer r);
        // release lands at posedge+60, +80, +95, +95 (next cycle), +35 (next cycle), +95 (two cycles later)
        case (r % 6)
            0: pick_hold = 20;
            1: pick_hold = 40;
            2: pick_hold = 55;
            3: pick_hold = 155;
            4: pick_hold = 195;
            default: pick_hold = 255;
        endcase
    endfunction

    // number of subtractions of the subtractive Euclid algorithm (a,b >= 1)
    function automatic integer steps(input [7:0] a0, input [7:0] b0);
        reg [7:0] x, y;
        integer n;
        begin
            x = a0; y = b0; n = 0;
            while (x != y) begin
                if (x > y) x = x - y; else y = y - x;
                n = n + 1;
            end
            steps = n;
        end
    endfunction

    // Issue one request while idle, then run through the whole computation.
    //  busy_mode 0: vld_in low during the computation
    //  busy_mode 1: random requests (also with a zero operand) while the computation is running (edges 1..k+1; edge k+2 and later are never used)
    //  busy_mode 2: as 1 plus forced requests incl. zero operands at fixed edges
    task automatic do_req(input [7:0] a, input [7:0] b, input integer busy_mode);
        integer k, j;
        begin
            k = steps(a, b);
            tick; A = a; B = b; vld_in = 1;           // sampled by the loading edge
            tick; vld_in = 0; A = $urandom; B = $urandom;   // operands change right after the loading edge
            for (j = 1; j <= k + 1; j = j + 1) begin  // values set here are sampled by edge j (a subtraction edge, or the equality-detect edge k+1)
                vld_in = 0; A = $urandom; B = $urandom;
                if (busy_mode != 0 && $urandom_range(0, 99) < 25) begin
                    vld_in = 1;
                    if ($urandom_range(0, 3) == 0) A = 0;
                    if ($urandom_range(0, 3) == 0) B = 0;
                end
                if (busy_mode == 2) begin
                    if (j == 1)   begin vld_in = 1; A = 8'd0;  B = 8'd9;  end
                    if (j == 2)   begin vld_in = 1; A = 8'd9;  B = 8'd0;  end
                    if (j == 3)   begin vld_in = 1; A = 8'd0;  B = 8'd0;  end
                    if (j == 5)   begin vld_in = 1; A = 8'd6;  B = 8'd4;  end
                    if (j == k)   begin vld_in = 1; A = 8'd10; B = 8'd15; end
                    if (j == k+1) begin vld_in = 1; A = 8'd0;  B = 8'd15; end
                    if (j == k/2) begin vld_in = 1; A = 8'd12; B = 8'd18; end
                end
                tick;
            end
            vld_in = 0; A = $urandom; B = $urandom;
            repeat (6) tick;                          // edges k+1 .. k+6 : detection, vld_out, idle again
        end
    endtask

    integer i, a_i, b_i;
    reg [7:0] ra, rb;


    initial begin
        rst_n = 1; vld_in = 0; A = 8'd0; B = 8'd0;
        #5 rst_n = 0;          // falling edge before the first clock edge: outputs must be at reset values at the first edge
        #185 rst_n = 1;
        repeat (3) tick;
        // basic and corner pairs
        do_req(8'd6, 8'd4, 0);
        do_req(8'd1, 8'd1, 0);
        do_req(8'd7, 8'd7, 0);
        do_req(8'd255, 8'd255, 0);
        do_req(8'd12, 8'd18, 0);
        do_req(8'd18, 8'd12, 0);
        do_req(8'd1, 8'd2, 1);
        do_req(8'd2, 8'd1, 1);
        do_req(8'd13, 8'd7, 1);
        do_req(8'd16, 8'd8, 1);
        do_req(8'd8, 8'd16, 0);
        do_req(8'd100, 8'd75, 1);
        do_req(8'd254, 8'd255, 1);
        do_req(8'd255, 8'd254, 0);
        do_req(8'd250, 8'd25, 1);
        do_req(8'd17, 8'd19, 1);
        do_req(8'd128, 8'd96, 0);
        do_req(8'd3, 8'd255, 1);
        do_req(8'd200, 8'd3, 1);
        do_req(8'd2, 8'd255, 0);
        do_req(8'd240, 8'd180, 1);
        // request on consecutive idle cycles right after a result (gap of 6 cycles is used by do_req)
        // reset while a computation is running (asynchronous, between edges), then idle: no vld_out may appear
        tick; A = 8'd200; B = 8'd3; vld_in = 1;
        tick; vld_in = 0;
        repeat (10) tick;
        arst(40);
        repeat (300) tick;
        do_req(8'd9, 8'd6, 1);
        // reset while vld_out is high
        tick; A = 8'd6; B = 8'd4; vld_in = 1;
        tick; vld_in = 0;
        repeat (4) tick;        // +10 after the edge that raised vld_out
        arst(55);
        repeat (6) tick;
        do_req(8'd21, 8'd14, 0);
        // reset one cycle before the result
        tick; A = 8'd6; B = 8'd4; vld_in = 1;
        tick; vld_in = 0;
        repeat (3) tick;
        arst(155);
        repeat (8) tick;
        do_req(8'd30, 8'd45, 1);
        // the 255/1 pair: all requests below arrive while its 254-step computation is running
        do_req(8'd255, 8'd1, 2);
        do_req(8'd1, 8'd255, 2);
        // random pairs (both operands non-zero), every request issued while idle
        for (i = 0; i < 350; i = i + 1) begin
            ra = $urandom; rb = $urandom;
            case ($urandom_range(0, 5))
                0: begin ra = $urandom_range(1, 15);  rb = $urandom_range(1, 15); end
                1: begin ra = $urandom_range(1, 255); rb = $urandom_range(1, 4);  end
                2: begin rb = $urandom_range(1, 255); ra = rb * $urandom_range(1, 3); if (ra == 0) ra = 8'd255; end
                default: ;
            endcase
            if (ra == 0) ra = 8'd1 + $urandom_range(0, 200);
            if (rb == 0) rb = 8'd1 + $urandom_range(0, 200);
            do_req(ra, rb, $urandom_range(0, 1));
        end
        // a second long computation with the final requests while busy
        do_req(8'd255, 8'd1, 2);
        repeat (4) tick;
        $finish;
    end

    final begin
        $display("Mismatches: %1d in %1d samples", errors, samples);
    end

    // watchdog (never reached in a normal run)
    initial begin
        #50000000;
        $display("TIMEOUT");
        $finish;
    end
endmodule
