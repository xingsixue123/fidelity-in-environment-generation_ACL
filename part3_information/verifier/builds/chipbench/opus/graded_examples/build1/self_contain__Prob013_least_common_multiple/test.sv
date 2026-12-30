`timescale 1 ps/1 ps

module stimulus_gen (
    input              clk,
    output logic       rst_n,
    output logic [7:0] A,
    output logic [7:0] B,
    output logic       vld_in
);
    // Must be called right after a posedge. One-cycle vld_in pulse with operands a, b;
    // A/B are garbage while vld_in is low. Returns right after the posedge that ends
    // the (reference) vld_out pulse.
    task automatic compute(input logic [7:0] a, input logic [7:0] b);
        int n;
        vld_in <= 1'b1; A <= a; B <= b;
        @(posedge clk);
        vld_in <= 1'b0; A <= $urandom; B <= $urandom;
        n = 0;
        do begin
            @(posedge clk);
            A <= $urandom; B <= $urandom;
            n++;
        end while (tb.vld_out_ref !== 1'b1 && n < 400);
    endtask

    task automatic idle(input int n);
        repeat (n) begin
            @(posedge clk);
            A <= $urandom; B <= $urandom;
        end
    endtask

    function automatic logic [7:0] nz();
        logic [7:0] v;
        v = $urandom;
        return (v == 0) ? 8'd1 : v;
    endfunction

    logic [7:0] x, y, g;

    initial begin
        rst_n <= 1'b0; vld_in <= 1'b0; A <= 8'd0; B <= 8'd0;
        @(posedge clk); vld_in <= 1'b1; A <= 8'd12; B <= 8'd18;   // ignored while in reset
        @(posedge clk); vld_in <= 1'b0;
        @(posedge clk); rst_n <= 1'b1;
        idle(2);

        // Directed: equal operands (shortest path), 1s, multiples, coprimes, extremes
        compute(8'd12, 8'd18);
        compute(8'd7, 8'd7);
        compute(8'd1, 8'd1);
        compute(8'd1, 8'd200);
        compute(8'd200, 8'd1);
        compute(8'd255, 8'd255);
        compute(8'd255, 8'd254);
        compute(8'd254, 8'd255);
        compute(8'd128, 8'd64);
        compute(8'd36, 8'd48);
        compute(8'd17, 8'd5);
        compute(8'd2, 8'd3);
        compute(8'd255, 8'd1);
        compute(8'd240, 8'd180);
        idle(3);
        compute(8'd6, 8'd4);
        idle(1);
        compute(8'd100, 8'd75);

        // Reset in the middle of a computation (FSM must return to idle, no result pulse)
        vld_in <= 1'b1; A <= 8'd250; B <= 8'd3;
        @(posedge clk); vld_in <= 1'b0; A <= $urandom; B <= $urandom;
        idle(10);
        #3 rst_n = 1'b0;
        idle(2);
        #2 rst_n = 1'b1;
        idle(3);
        compute(8'd21, 8'd14);
        // Reset while vld_out is high
        vld_in <= 1'b1; A <= 8'd9; B <= 8'd9;
        @(posedge clk); vld_in <= 1'b0;
        idle(2);                 // vld_out rises at this edge
        #2 rst_n = 1'b0;
        idle(1);
        #6 rst_n = 1'b1;
        idle(2);
        // Reset asserted on a clock edge during a computation
        vld_in <= 1'b1; A <= 8'd99; B <= 8'd45;
        @(posedge clk); vld_in <= 1'b0;
        idle(4);
        rst_n <= 1'b0;
        idle(2);
        rst_n <= 1'b1;
        idle(1);
        compute(8'd45, 8'd99);

        // Random operands (non-zero), biased to interesting relations
        for (int k = 0; k < 400; k++) begin
            case ($urandom_range(0, 7))
                0: begin x = nz(); y = x; end                                  // equal
                1: begin x = $urandom_range(1, 15); y = x * $urandom_range(1, 255 / x); end  // multiple
                2: begin x = $urandom_range(1, 16); y = $urandom_range(1, 16); end          // small
                3: begin g = $urandom_range(2, 12); x = g * $urandom_range(1, 255 / g); y = g * $urandom_range(1, 255 / g); end
                default: begin x = nz(); y = nz(); end
            endcase
            if ($urandom % 2) compute(x, y); else compute(y, x);
            idle($urandom_range(0, 2) == 0 ? $urandom_range(1, 5) : 0);
            if (k == 150 || k == 300) begin
                vld_in <= 1'b1; A <= nz(); B <= nz();
                @(posedge clk); vld_in <= 1'b0;
                idle($urandom_range(0, 6));
                #($urandom_range(1, 3)) rst_n = 1'b0;
                idle($urandom_range(1, 3));
                #($urandom_range(1, 8)) rst_n = 1'b1;
                idle(1);
            end
        end
        idle(3);
        #1 $finish;
    end
endmodule

module tb();
    typedef struct packed {
        int errors;
        int errortime;
        int errors_lcm_out;
        int errortime_lcm_out;
        int errors_mcd_out;
        int errortime_mcd_out;
        int errors_vld_out;
        int errortime_vld_out;
        int clocks;
    } stats;
    stats stats1;

    reg clk = 0;
    initial forever #5 clk = ~clk;

    logic        rst_n, vld_in;
    logic [7:0]  A, B;
    logic [15:0] lcm_out_ref, lcm_out_dut;
    logic [7:0]  mcd_out_ref, mcd_out_dut;
    logic        vld_out_ref, vld_out_dut;

    stimulus_gen stim1 (.clk, .rst_n, .A, .B, .vld_in);
    RefModule good1 (.clk(clk), .rst_n(rst_n), .A(A), .B(B), .vld_in(vld_in),
                     .lcm_out(lcm_out_ref), .mcd_out(mcd_out_ref), .vld_out(vld_out_ref));
    TopModule top_module1 (.clk(clk), .rst_n(rst_n), .A(A), .B(B), .vld_in(vld_in),
                           .lcm_out(lcm_out_dut), .mcd_out(mcd_out_dut), .vld_out(vld_out_dut));

    // X/Z in the reference output means "don't care"; X/Z in the DUT output
    // where the reference is known is a mismatch.
    wire tb_match = ( { lcm_out_ref, mcd_out_ref, vld_out_ref } ===
                      ( { lcm_out_ref, mcd_out_ref, vld_out_ref } ^ { lcm_out_dut, mcd_out_dut, vld_out_dut } ^ { lcm_out_ref, mcd_out_ref, vld_out_ref } ) );

    // Sample 1 time unit before every clock edge (all signals settled).
    always begin
        #4;
        stats1.clocks++;
        if (!tb_match) begin
            if (stats1.errors == 0) stats1.errortime = $time;
            stats1.errors++;
        end
        if (lcm_out_ref !== (lcm_out_ref ^ lcm_out_dut ^ lcm_out_ref)) begin
            if (stats1.errors_lcm_out == 0) stats1.errortime_lcm_out = $time;
            stats1.errors_lcm_out++;
        end
        if (mcd_out_ref !== (mcd_out_ref ^ mcd_out_dut ^ mcd_out_ref)) begin
            if (stats1.errors_mcd_out == 0) stats1.errortime_mcd_out = $time;
            stats1.errors_mcd_out++;
        end
        if (vld_out_ref !== (vld_out_ref ^ vld_out_dut ^ vld_out_ref)) begin
            if (stats1.errors_vld_out == 0) stats1.errortime_vld_out = $time;
            stats1.errors_vld_out++;
        end
        #1;
    end

    final begin
        if (stats1.errors_lcm_out) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "lcm_out", stats1.errors_lcm_out, stats1.errortime_lcm_out);
        else $display("Hint: Output '%s' has no mismatches.", "lcm_out");
        if (stats1.errors_mcd_out) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "mcd_out", stats1.errors_mcd_out, stats1.errortime_mcd_out);
        else $display("Hint: Output '%s' has no mismatches.", "mcd_out");
        if (stats1.errors_vld_out) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "vld_out", stats1.errors_vld_out, stats1.errortime_vld_out);
        else $display("Hint: Output '%s' has no mismatches.", "vld_out");
        $display("Hint: Total mismatched samples is %1d out of %1d samples\n", stats1.errors, stats1.clocks);
        $display("Simulation finished at %0d ps", $time);
        $display("Mismatches: %1d in %1d samples", stats1.errors, stats1.clocks);
    end

    initial begin
        #1000000
        $display("TIMEOUT");
        $finish();
    end
endmodule
