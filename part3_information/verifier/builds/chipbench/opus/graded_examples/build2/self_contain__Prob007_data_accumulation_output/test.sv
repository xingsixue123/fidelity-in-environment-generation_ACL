`timescale 1 ps/1 ps

// Accumulate 4 inputs (valid/ready on both sides, ready_a = !valid_b | ready_b,
// data_out = running sum updated after every accepted input, valid_b after the 4th).
// Clock period 10; inputs change right after posedges (protocol-compliant upstream:
// data/valid held until accepted); ready_a, valid_b, data_out compared at every
// negedge and 1 time unit before every posedge. Reset is not specified as asynchronous: it is asserted/released right
// after a posedge and samples between assertion and the next clock edge are skipped.
module tb();

    reg clk = 0;
    initial forever #5 clk = ~clk;

    logic       rst_n, valid_a, ready_b;
    logic [7:0] data_in;
    wire        ready_a_ref, ready_a_dut, valid_b_ref, valid_b_dut;
    wire  [9:0] data_out_ref, data_out_dut;

    int errors = 0, errortime = 0, samples = 0;
    int e_r = 0, et_r = 0, e_v = 0, et_v = 0, e_d = 0, et_d = 0;
    bit chk = 1;

    RefModule good1 (.clk(clk), .rst_n(rst_n), .data_in(data_in), .valid_a(valid_a), .ready_b(ready_b),
                     .ready_a(ready_a_ref), .valid_b(valid_b_ref), .data_out(data_out_ref));
    TopModule top_module1 (.clk(clk), .rst_n(rst_n), .data_in(data_in), .valid_a(valid_a), .ready_b(ready_b),
                     .ready_a(ready_a_dut), .valid_b(valid_b_dut), .data_out(data_out_dut));

    wire [11:0] r_all = {ready_a_ref, valid_b_ref, data_out_ref};
    wire [11:0] d_all = {ready_a_dut, valid_b_dut, data_out_dut};

    task automatic sample();
        samples++;
        if (r_all !== (r_all ^ d_all ^ r_all)) begin
            if (errors == 0) errortime = $time;
            errors++;
        end
        if (ready_a_ref !== (ready_a_ref ^ ready_a_dut ^ ready_a_ref)) begin if (e_r == 0) et_r = $time; e_r++; end
        if (valid_b_ref !== (valid_b_ref ^ valid_b_dut ^ valid_b_ref)) begin if (e_v == 0) et_v = $time; e_v++; end
        if (data_out_ref !== (data_out_ref ^ data_out_dut ^ data_out_ref)) begin if (e_d == 0) et_d = $time; e_d++; end
    endtask

    // compare mid-cycle (negedge) and 1 time unit before every posedge
    always @(negedge clk) begin if (chk) sample(); #4 if (chk) sample(); end

    // upstream/downstream behaviour: pv = % probability of offering a new item,
    // pr = % probability of ready_b being high in a cycle
    int pv = 100, pr = 100;
    bit run_traffic = 0;
    bit force_max = 0;

    // traffic generator: runs on every posedge; reads the reference's ready_a before
    // the edge's updates (value used for the handshake at this edge)
    always @(posedge clk) begin
        if (run_traffic) begin
            if (!valid_a || ready_a_ref) begin          // current item consumed (or none)
                valid_a <= ($urandom_range(1, 100) <= pv);
                data_in <= force_max ? 8'hFF : (($urandom_range(0, 9) == 0) ? 8'hFF : $urandom);
            end
            ready_b <= ($urandom_range(1, 100) <= pr);
        end
    end

    task automatic phase(input int v, input int r, input int cycles);
        pv = v; pr = r;
        repeat (cycles) @(posedge clk);
    endtask

    task automatic do_reset(input int cycles);
        chk = 0;
        rst_n <= 0;                 // asserted right after a posedge
        repeat (cycles) @(posedge clk);
        chk = 1;
        rst_n <= 1;                 // released right after a posedge
    endtask

    initial begin
        rst_n = 0; valid_a = 0; ready_b = 0; data_in = 0;
        chk = 0;
        @(posedge clk);
        chk = 1;
        repeat (2) @(posedge clk);
        rst_n <= 1;
        // directed: full speed, no bubbles
        valid_a <= 1; data_in <= 8'd1; ready_b <= 1;
        @(posedge clk);
        run_traffic = 1;
        phase(100, 100, 40);
        // maximum values: 4 x 255 = 1020
        force_max = 1; phase(100, 100, 12); phase(100, 0, 6); phase(100, 100, 8); force_max = 0;
        // downstream stalls (back-pressure) with full upstream
        phase(100, 0, 10); phase(100, 100, 5); phase(100, 30, 60);
        // sparse upstream, always-ready downstream
        phase(30, 100, 60);
        // sparse both
        phase(50, 50, 100);
        // reset in the middle of a group and while valid_b is waiting
        phase(100, 100, 2); do_reset(2); phase(100, 100, 10);
        phase(100, 0, 9); do_reset(1); phase(100, 100, 10);
        // random phases with occasional resets
        for (int n = 0; n < 60; n++) begin
            if ($urandom_range(0, 9) == 0) do_reset($urandom_range(1, 3));
            phase($urandom_range(10, 100), $urandom_range(0, 100), $urandom_range(5, 60));
        end
        phase(100, 100, 10);
        @(negedge clk);
        #1 $finish;
    end

    final begin
        if (e_r) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "ready_a", e_r, et_r);
        else $display("Hint: Output '%s' has no mismatches.", "ready_a");
        if (e_v) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "valid_b", e_v, et_v);
        else $display("Hint: Output '%s' has no mismatches.", "valid_b");
        if (e_d) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "data_out", e_d, et_d);
        else $display("Hint: Output '%s' has no mismatches.", "data_out");
        $display("Hint: Total mismatched samples is %1d out of %1d samples\n", errors, samples);
        $display("Simulation finished at %0d ps", $time);
        $display("Mismatches: %1d in %1d samples", errors, samples);
    end

    initial begin
        #10000000
        $display("TIMEOUT");
        $finish();
    end

endmodule
