`timescale 1 ps/1 ps

// LCM / GCD unit. Clock period 10 (posedges at 5,15,...); inputs change right
// after posedges; outputs are sampled twice per cycle (3 time units after each
// clock edge).
// - vld_out is compared at every sample (exact cycle of the one-cycle pulse:
//   subtractive Euclid, one step per cycle, + one Finish cycle after a==b).
// - lcm_out / mcd_out are compared only while the reference vld_out is 1.
// - vld_in is a one-cycle pulse issued only while the unit is idle (at least one
//   cycle after the previous vld_out pulse ended); A and B are random (non-zero)
//   at all other times, so designs must latch the operands.
// - Operands are 1..255 (0 has no well defined GCD/LCM behaviour in the spec).
// - rst_n (active low, not specified asynchronous) is asserted/released right
//   after posedges, samples are skipped while rst_n is low until a posedge
//   occurred inside the reset.
module tb();

    reg clk = 0;
    initial forever #5 clk = ~clk;

    logic       rst_n, vld_in;
    logic [7:0] A, B;
    wire [15:0] lcm_ref, lcm_dut;
    wire [7:0]  mcd_ref, mcd_dut;
    wire        vld_ref, vld_dut;

    int errors = 0, errortime = 0, samples = 0;
    int errors_lcm = 0, errortime_lcm = 0, errors_mcd = 0, errortime_mcd = 0, errors_vld = 0, errortime_vld = 0;
    int results = 0;

    RefModule good1 (.clk(clk), .rst_n(rst_n), .A(A), .B(B), .vld_in(vld_in),
                     .lcm_out(lcm_ref), .mcd_out(mcd_ref), .vld_out(vld_ref));
    TopModule top_module1 (.clk(clk), .rst_n(rst_n), .A(A), .B(B), .vld_in(vld_in),
                     .lcm_out(lcm_dut), .mcd_out(mcd_dut), .vld_out(vld_dut));

    bit rst_settled = 0;
    always @(posedge clk) rst_settled <= !rst_n;

    task automatic sample;
        bit bad;
        if (rst_n || rst_settled) begin
            samples++;
            bad = 0;
            if (vld_ref !== (vld_ref ^ vld_dut ^ vld_ref)) begin
                if (errors_vld == 0) errortime_vld = $time;
                errors_vld++; bad = 1;
            end
            if (vld_ref === 1'b1) begin
                if (lcm_ref !== (lcm_ref ^ lcm_dut ^ lcm_ref)) begin
                    if (errors_lcm == 0) errortime_lcm = $time;
                    errors_lcm++; bad = 1;
                end
                if (mcd_ref !== (mcd_ref ^ mcd_dut ^ mcd_ref)) begin
                    if (errors_mcd == 0) errortime_mcd = $time;
                    errors_mcd++; bad = 1;
                end
            end
            if (bad) begin
                if (errors == 0) errortime = $time;
                errors++;
            end
        end
    endtask
    always @(posedge clk) #3 sample();
    always @(negedge clk) #3 sample();
    always @(posedge clk) #3 if (vld_ref === 1'b1) results++;

    // drive random non-zero operands while not valid
    task automatic idle_cycle;
        @(posedge clk) begin
            vld_in <= 0;
            A <= $urandom_range(1, 255);
            B <= $urandom_range(1, 255);
        end
    endtask

    // one complete operation: pulse vld_in, wait for the result (or a timeout),
    // then wait for vld_out to drop plus 'gap' idle cycles
    task automatic op(input [7:0] a, input [7:0] b, input int gap);
        int n;
        @(posedge clk) begin vld_in <= 1; A <= a; B <= b; end
        idle_cycle();
        n = 0;
        while (vld_ref !== 1'b1 && n < 400) begin idle_cycle(); n++; end
        while (vld_ref === 1'b1) idle_cycle();
        repeat (gap) idle_cycle();
    endtask

    task automatic do_reset(input int cycles);
        @(posedge clk) begin rst_n <= 0; vld_in <= 0; end
        repeat (cycles) idle_cycle();
        @(posedge clk) rst_n <= 1;
        idle_cycle();
    endtask

    initial begin
        rst_n = 0; vld_in = 0; A = 0; B = 0;
        repeat (3) @(posedge clk);
        rst_n <= 1;
        idle_cycle();
        // directed
        op(8'd12, 8'd18, 1);
        op(8'd7, 8'd7, 1);
        op(8'd1, 8'd1, 2);
        op(8'd1, 8'd255, 1);
        op(8'd255, 8'd1, 3);
        op(8'd255, 8'd254, 1);
        op(8'd128, 8'd64, 1);
        op(8'd200, 8'd8, 1);
        op(8'd17, 8'd19, 1);
        op(8'd250, 8'd251, 1);
        op(8'd96, 8'd36, 1);
        op(8'd2, 8'd3, 4);
        // reset in the middle of a computation, then a new one
        @(posedge clk) begin vld_in <= 1; A <= 8'd200; B <= 8'd3; end
        repeat (10) idle_cycle();
        do_reset(2);
        op(8'd45, 8'd75, 1);
        // reset in the Finish cycle region
        @(posedge clk) begin vld_in <= 1; A <= 8'd9; B <= 8'd9; end
        idle_cycle();
        do_reset(1);
        op(8'd21, 8'd6, 1);
        // random operations
        repeat (600) begin
            int r;
            r = $urandom_range(0, 99);
            if (r < 3) do_reset($urandom_range(1, 3));
            else if (r < 10) begin
                bit [7:0] x;
                x = $urandom_range(1, 255);
                op(x, x, $urandom_range(1, 4));
            end
            else if (r < 30) begin
                bit [7:0] g;
                g = $urandom_range(1, 20);
                op(g * $urandom_range(1, 255 / g), g * $urandom_range(1, 255 / g), $urandom_range(1, 4));
            end
            else op($urandom_range(1, 255), $urandom_range(1, 255), $urandom_range(1, 4));
        end
        repeat (5) idle_cycle();
        #1 $finish;
    end

    final begin
        if (errors_lcm) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "lcm_out", errors_lcm, errortime_lcm);
        else $display("Hint: Output '%s' has no mismatches.", "lcm_out");
        if (errors_mcd) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "mcd_out", errors_mcd, errortime_mcd);
        else $display("Hint: Output '%s' has no mismatches.", "mcd_out");
        if (errors_vld) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "vld_out", errors_vld, errortime_vld);
        else $display("Hint: Output '%s' has no mismatches.", "vld_out");
        $display("Hint: %0d results checked", results);
        $display("Hint: Total mismatched samples is %1d out of %1d samples\n", errors, samples);
        $display("Simulation finished at %0d ps", $time);
        $display("Mismatches: %1d in %1d samples", errors, samples);
    end

    initial begin
        #20000000
        $display("TIMEOUT");
        $finish();
    end

endmodule
