`timescale 1 ps/1 ps
`default_nettype wire

module tb_stim (
    input              clk,
    input              ref_vld,     // reference vld_out (used only to pace the stimulus)
    output logic       rst_n,
    output logic [7:0] A,
    output logic [7:0] B,
    output logic       vld_in
);
    function automatic logic [7:0] nz8();   // random non-zero operand
        return 8'($urandom_range(1, 255));
    endfunction

    // inputs change 2 time units after the rising edge (posedges at 5, 15, ...)
    task automatic idle_cycles(input int n);
        repeat (n) begin
            @(posedge clk); #2;
            vld_in = 1'b0; A = $urandom; B = $urandom;   // A/B are only meaningful with vld_in
        end
    endtask

    // one-cycle vld_in pulse, then wait (bounded) for the result pulse
    task automatic run_one(input logic [7:0] a, input logic [7:0] b, input int gap);
        int n;
        @(posedge clk); #2;
        vld_in = 1'b1; A = a; B = b;
        @(posedge clk); #2;
        vld_in = 1'b0; A = $urandom; B = $urandom;
        n = 0;
        while (ref_vld !== 1'b1 && n < 600) begin
            @(posedge clk); #2;
            A = $urandom; B = $urandom;
            n++;
        end
        // the next request is presented in the cycle after the vld_out cycle (or later)
        idle_cycles(gap);
    endtask

    // start a computation and reset it asynchronously/synchronously after 'after' cycles
    task automatic run_reset(input logic [7:0] a, input logic [7:0] b, input int after, input int held);
        @(posedge clk); #2;
        vld_in = 1'b1; A = a; B = b;
        @(posedge clk); #2;
        vld_in = 1'b0; A = $urandom; B = $urandom;
        repeat (after) @(posedge clk);
        #($urandom_range(3, 8)) rst_n = 1'b0;            // between edges
        repeat (held) @(posedge clk);                    // held over >= 1 rising edge
        #($urandom_range(3, 8)) rst_n = 1'b1;            // released between edges
        idle_cycles($urandom_range(1, 3));
    endtask

    int i, j;
    initial begin
        rst_n = 1'b1; vld_in = 1'b0; A = 8'd0; B = 8'd0;
        #2 rst_n = 1'b0;
        repeat (2) @(posedge clk);
        #4 rst_n = 1'b1;
        idle_cycles(2);
        // directed corner cases
        run_one(8'd1,   8'd1,   0);
        run_one(8'd255, 8'd255, 1);
        run_one(8'd12,  8'd18,  0);
        run_one(8'd18,  8'd12,  2);
        run_one(8'd255, 8'd1,   0);    // 254 subtraction steps
        run_one(8'd1,   8'd255, 0);
        run_one(8'd255, 8'd254, 3);    // coprime, LCM = 64770 (needs 16 bits)
        run_one(8'd254, 8'd255, 0);
        run_one(8'd128, 8'd64,  0);
        run_one(8'd64,  8'd128, 1);
        run_one(8'd17,  8'd13,  0);
        run_one(8'd251, 8'd241, 0);    // two primes
        run_one(8'd200, 8'd150, 5);
        run_one(8'd7,   8'd7,   0);
        run_one(8'd2,   8'd1,   0);
        run_one(8'd1,   8'd2,   0);
        run_one(8'd240, 8'd16,  0);
        run_one(8'd99,  8'd66,  0);
        // all small operand pairs
        for (i = 1; i <= 12; i++)
            for (j = 1; j <= 12; j++)
                run_one(i[7:0], j[7:0], $urandom_range(0, 2));
        // long idle
        idle_cycles(25);
        // resets in the middle of a computation, in the Finish cycle and with the result pending
        run_reset(8'd255, 8'd1, 0, 1);
        run_one(8'd30, 8'd45, 0);
        run_reset(8'd255, 8'd2, 20, 2);
        run_one(8'd77, 8'd91, 1);
        run_reset(8'd6, 8'd4, 2, 1);       // 6,4 -> 2,4 -> 2,2 : edge 3 = FINISH state
        run_one(8'd5, 8'd3, 0);
        run_reset(8'd6, 8'd4, 3, 1);       // reset while the result is being latched
        run_one(8'd9, 8'd6, 0);
        run_reset(8'd6, 8'd4, 4, 3);       // reset during the vld_out cycle
        run_one(8'd100, 8'd75, 0);
        for (i = 0; i < 20; i++) begin
            run_reset(nz8(), nz8(), $urandom_range(0, 12), $urandom_range(1, 3));
            run_one(nz8(), nz8(), $urandom_range(0, 3));
        end
        // random operand pairs
        for (i = 0; i < 300; i++) begin
            case ($urandom % 4)
                0: run_one(nz8(), nz8(), $urandom_range(0, 6));
                1: run_one(8'($urandom_range(1, 16)), nz8(), $urandom_range(0, 2));
                2: begin
                       logic [7:0] g;
                       g = 8'($urandom_range(1, 20));
                       run_one(8'(g * $urandom_range(1, 255 / g)), 8'(g * $urandom_range(1, 255 / g)), 0);
                   end
                default: run_one(nz8(), 8'($urandom_range(1, 16)), $urandom_range(0, 2));
            endcase
        end
        idle_cycles(5);
        #1 $finish;
    end
endmodule

module tb();
    int errors = 0, errortime = 0, samples = 0;
    int errors_lcm_out = 0, errortime_lcm_out = 0;
    int errors_mcd_out = 0, errortime_mcd_out = 0;
    int errors_vld_out = 0, errortime_vld_out = 0;

    reg clk = 0;
    initial forever #5 clk = ~clk;   // edges at 5, 10, 15, ...

    logic        rst_n, vld_in;
    logic [7:0]  A, B;
    logic [15:0] lcm_out_ref, lcm_out_dut;
    logic [7:0]  mcd_out_ref, mcd_out_dut;
    logic        vld_out_ref, vld_out_dut;

    tb_stim stim1 (.clk(clk), .ref_vld(vld_out_ref), .rst_n(rst_n), .A(A), .B(B), .vld_in(vld_in));

    RefModule good1 (.clk(clk), .rst_n(rst_n), .A(A), .B(B), .vld_in(vld_in),
                     .lcm_out(lcm_out_ref), .mcd_out(mcd_out_ref), .vld_out(vld_out_ref));
    TopModule top_module1 (.clk(clk), .rst_n(rst_n), .A(A), .B(B), .vld_in(vld_in),
                     .lcm_out(lcm_out_dut), .mcd_out(mcd_out_dut), .vld_out(vld_out_dut));

    // race-free sampling: 1 time unit before every clock edge (t = 4, 9, 14, ...)
    initial begin
        #4;
        forever begin
            logic bad;
            samples++;
            bad = 1'b0;
            if (lcm_out_ref !== (lcm_out_ref ^ lcm_out_dut ^ lcm_out_ref)) begin
                if (errors_lcm_out == 0) errortime_lcm_out = $time;
                errors_lcm_out++; bad = 1'b1;
            end
            if (mcd_out_ref !== (mcd_out_ref ^ mcd_out_dut ^ mcd_out_ref)) begin
                if (errors_mcd_out == 0) errortime_mcd_out = $time;
                errors_mcd_out++; bad = 1'b1;
            end
            if (vld_out_ref !== (vld_out_ref ^ vld_out_dut ^ vld_out_ref)) begin
                if (errors_vld_out == 0) errortime_vld_out = $time;
                errors_vld_out++; bad = 1'b1;
            end
            if (bad) begin
                if (errors == 0) errortime = $time;
                errors++;
            end
            #5;
        end
    end

    final begin
        if (errors_lcm_out) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "lcm_out", errors_lcm_out, errortime_lcm_out);
        else $display("Hint: Output '%s' has no mismatches.", "lcm_out");
        if (errors_mcd_out) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "mcd_out", errors_mcd_out, errortime_mcd_out);
        else $display("Hint: Output '%s' has no mismatches.", "mcd_out");
        if (errors_vld_out) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "vld_out", errors_vld_out, errortime_vld_out);
        else $display("Hint: Output '%s' has no mismatches.", "vld_out");
        $display("Hint: Total mismatched samples is %1d out of %1d samples\n", errors, samples);
        $display("Simulation finished at %0d ps", $time);
        $display("Mismatches: %1d in %1d samples", errors, samples);
    end

    initial begin
        #5000000
        $display("TIMEOUT");
        $finish();
    end
endmodule
