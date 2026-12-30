`timescale 1 ps/1 ps

module tb();

    reg clk = 1'b0;
    initial forever #5 clk = ~clk;   // posedges at 5,15,25,... negedges at 10,20,...

    logic rst_n;
    logic [7:0] A;
    logic [7:0] B;
    logic vld_in;
    logic [15:0] lcm_out_ref;
    logic [15:0] lcm_out_dut;
    logic [7:0] mcd_out_ref;
    logic [7:0] mcd_out_dut;
    logic vld_out_ref;
    logic vld_out_dut;

    // ---- statistics ----
    int errors = 0, errortime = 0, samples = 0, shown = 0;
    int errors_lcm_out = 0, errortime_lcm_out = 0;
    int errors_mcd_out = 0, errortime_mcd_out = 0;
    int errors_vld_out = 0, errortime_vld_out = 0;
    int aux_errors = 0, aux_errortime = 0;
    bit check_en = 1'b0;   // stimulus enables comparison once the run has started

    bit check_tx = 1'b0;
    int pending = 0, ref_pending = 0, max_lat = 0;
    longint req_time = 0;
    // number of subtraction steps of the iterative (subtractive) reduction
    function automatic int sub_steps(input logic [7:0] x, input logic [7:0] y);
        sub_steps = 0;
        while (x != y) begin
            if (x > y) x = x - y; else y = y - x;
            sub_steps++;
        end
    endfunction
    logic [7:0]  exp_g;
    logic [15:0] exp_l;
    function automatic logic [7:0] gcd(input logic [7:0] x, input logic [7:0] y);
        logic [7:0] t;
        while (y != 0) begin t = x % y; x = y; y = t; end
        gcd = x;
    endfunction
    // design outputs are checked (mid-cycle) whenever vld_out is high: exactly one one-cycle
    // pulse per request, carrying LCM and GCD of the request's A and B
    always @(negedge clk) if (check_tx && rst_n) begin
        if (vld_out_dut === 1'b1) begin
            if (pending == 0) aux_fail("vld_out high without a pending request (or longer than one cycle)");
            else begin
                // latency is not fixed exactly (depends on the reduction scheme), but the result must
                // follow the reduction promptly: at most 4 cycles per subtraction step + 40 cycles
                if (($time - req_time) / 10 > max_lat)
                    aux_fail($sformatf("vld_out too late (%0d cycles after vld_in, limit %0d)", ($time - req_time) / 10, max_lat));
                if (mcd_out_dut !== exp_g || lcm_out_dut !== exp_l)
                    aux_fail($sformatf("wrong result: expected lcm=%0d gcd=%0d, got lcm=%0d gcd=%0d",
                                       exp_l, exp_g, lcm_out_dut, mcd_out_dut));
                else aux_pass();
                pending = 0;
            end
        end else if (vld_out_dut !== 1'b0) aux_fail("vld_out is X/Z");
        if (vld_out_ref === 1'b1) begin
            if (mcd_out_ref !== exp_g || lcm_out_ref !== exp_l) $display("INTERNAL: reference result");
            ref_pending = 0;
        end
    end

    RefModule good1 (
        .clk(clk),
        .rst_n(rst_n),
        .A(A),
        .B(B),
        .vld_in(vld_in),
        .lcm_out(lcm_out_ref),
        .mcd_out(mcd_out_ref),
        .vld_out(vld_out_ref) );

    TopModule top_module1 (
        .clk(clk),
        .rst_n(rst_n),
        .A(A),
        .B(B),
        .vld_in(vld_in),
        .lcm_out(lcm_out_dut),
        .mcd_out(mcd_out_dut),
        .vld_out(vld_out_dut) );

    task automatic do_check();
        bit bad;
        if (check_en) begin
            bad = 1'b0;
            samples++;
            if ((1'b0) && !((lcm_out_ref ^ lcm_out_dut ^ lcm_out_ref) === lcm_out_ref)) begin
                if (errors_lcm_out == 0) errortime_lcm_out = $time;
                errors_lcm_out++;
                bad = 1'b1;
                if (shown < 12) $display("Mismatch at time %0t: output lcm_out: expected %h, got %h", $time, lcm_out_ref, lcm_out_dut);
            end

            if ((1'b0) && !((mcd_out_ref ^ mcd_out_dut ^ mcd_out_ref) === mcd_out_ref)) begin
                if (errors_mcd_out == 0) errortime_mcd_out = $time;
                errors_mcd_out++;
                bad = 1'b1;
                if (shown < 12) $display("Mismatch at time %0t: output mcd_out: expected %h, got %h", $time, mcd_out_ref, mcd_out_dut);
            end

            if ((1'b0) && !((vld_out_ref ^ vld_out_dut ^ vld_out_ref) === vld_out_ref)) begin
                if (errors_vld_out == 0) errortime_vld_out = $time;
                errors_vld_out++;
                bad = 1'b1;
                if (shown < 12) $display("Mismatch at time %0t: output vld_out: expected %h, got %h", $time, vld_out_ref, vld_out_dut);
            end

            if (bad) begin
                if (errors == 0) errortime = $time;
                errors++;
                shown++;
            end
        end
    endtask

    // protocol / transaction level failures detected by the stimulus process
    task automatic aux_fail(input string msg);
        if (aux_errors == 0) aux_errortime = $time;
        aux_errors++;
        errors++;
        samples++;
        if (shown < 12) $display("Mismatch at time %0t: %s", $time, msg);
        shown++;
    endtask

    // a passed transaction level check counts as one sample
    task automatic aux_pass();
        samples++;
    endtask

    initial begin
        #4;
        forever begin
            do_check();
            #5;
        end
    end

    // ---- stimulus ----
    initial begin
        rst_n = 0; A = 0; B = 0; vld_in = 0;
        repeat (3) @(negedge clk);
        rst_n = 1;
        repeat (2) @(negedge clk);
        check_tx = 1'b1;
        for (int t = 0; t < 320; t++) begin
            logic [7:0] a, b;
            int k;
            k = $urandom_range(0, 19);
            case (k)
                0: begin a = $urandom_range(1, 255); b = a; end
                1: begin a = 255; b = 1; end
                2: begin a = 1; b = $urandom_range(1, 255); end
                3: begin a = 8'd128; b = 8'd64 >> $urandom_range(0, 6); end
                4: begin a = 8'd255; b = 8'd254; end
                5: begin a = $urandom_range(1, 15) * 16; b = $urandom_range(1, 15) * 12; end
                default: begin a = $urandom_range(1, 255); b = $urandom_range(1, 255); end
            endcase
            if (t == 0) begin a = 8'd12; b = 8'd18; end
            // idle cycles with random (invalid) operands
            repeat ($urandom_range(0, 3)) begin @(negedge clk); A = $urandom; B = $urandom; end
            @(negedge clk);
            A = a; B = b; vld_in = 1'b1;
            exp_g = gcd(a, b); exp_l = (a * b) / exp_g;
            max_lat = 4 * sub_steps(a, b) + 40;
            req_time = $time;
            pending = 1; ref_pending = 1;
            @(negedge clk);
            vld_in = 1'b0; A = $urandom; B = $urandom;
            // wait for both the design and the reference to finish (design: bounded wait)
            for (int c = 0; c < 3000 && (pending || ref_pending); c++) begin
                @(negedge clk);
                if ($urandom_range(0, 1)) begin A = $urandom; B = $urandom; end
            end
            if (pending) begin
                aux_fail($sformatf("no vld_out for A=%0d B=%0d", a, b));
                pending = 0;
                // bring the design back to a known state
                rst_n = 0; repeat (2) @(negedge clk); rst_n = 1; @(negedge clk);
            end
            if (t == 160) begin
                // reset between transactions
                rst_n = 0; repeat (2) @(negedge clk); rst_n = 1; @(negedge clk);
            end
        end
        repeat (5) @(negedge clk);
        $finish;
    end

    final begin
        if (errors_lcm_out) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "lcm_out", errors_lcm_out, errortime_lcm_out);
        else $display("Hint: Output '%s' has no mismatches.", "lcm_out");
        if (errors_mcd_out) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "mcd_out", errors_mcd_out, errortime_mcd_out);
        else $display("Hint: Output '%s' has no mismatches.", "mcd_out");
        if (errors_vld_out) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "vld_out", errors_vld_out, errortime_vld_out);
        else $display("Hint: Output '%s' has no mismatches.", "vld_out");
        if (aux_errors) $display("Hint: %0d protocol/transaction check failures. First at time %0d.", aux_errors, aux_errortime);
        $display("Hint: Total mismatched samples is %1d out of %1d samples\n", errors, samples);
        $display("Simulation finished at %0d ps", $time);
        $display("Mismatches: %1d in %1d samples", errors, samples);
    end

    initial begin
        #20000000;
        $display("TIMEOUT");
        $finish();
    end

endmodule
