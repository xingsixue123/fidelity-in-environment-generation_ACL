`timescale 1 ps/1 ps

// 24 -> 128 bit width converter (16 inputs = 3 outputs; outputs registered one
// cycle after the edge sampling the 6th/11th/16th valid input; first data in the
// high bits). Clock period 10; inputs change right after posedges; valid_out and
// data_out compared at every negedge, 1 time unit before every posedge, and right after asynchronous reset assertions
// (reset is asynchronous: mid-cycle assertions and edge-free pulses mid-stream).
module tb();

    reg clk = 0;
    initial forever #5 clk = ~clk;

    logic        rst_n, valid_in;
    logic [23:0] data_in;
    wire         valid_out_ref, valid_out_dut;
    wire [127:0] data_out_ref, data_out_dut;

    int errors = 0, errortime = 0, samples = 0;
    int e_v = 0, et_v = 0, e_d = 0, et_d = 0;

    RefModule good1 (.clk(clk), .rst_n(rst_n), .valid_in(valid_in), .data_in(data_in),
                     .valid_out(valid_out_ref), .data_out(data_out_ref));
    TopModule top_module1 (.clk(clk), .rst_n(rst_n), .valid_in(valid_in), .data_in(data_in),
                     .valid_out(valid_out_dut), .data_out(data_out_dut));

    wire [128:0] r_all = {valid_out_ref, data_out_ref};
    wire [128:0] d_all = {valid_out_dut, data_out_dut};

    task automatic sample();
        samples++;
        if (r_all !== (r_all ^ d_all ^ r_all)) begin
            if (errors == 0) errortime = $time;
            errors++;
        end
        if (valid_out_ref !== (valid_out_ref ^ valid_out_dut ^ valid_out_ref)) begin if (e_v == 0) et_v = $time; e_v++; end
        if (data_out_ref !== (data_out_ref ^ data_out_dut ^ data_out_ref)) begin if (e_d == 0) et_d = $time; e_d++; end
    endtask

    // compare mid-cycle (negedge) and 1 time unit before every posedge
    always @(negedge clk) begin sample(); #4 sample(); end

    function automatic [23:0] rnd24();
        return {$urandom} & 24'hFFFFFF;
    endfunction

    task automatic cyc(input logic v, input [23:0] d);
        valid_in <= v; data_in <= d;
        @(posedge clk);
    endtask

    // n valid inputs with up to maxgap invalid cycles (garbage data) before each
    task automatic inputs(input int n, input int maxgap);
        for (int i = 0; i < n; i++) begin
            repeat ($urandom_range(0, maxgap)) cyc(0, rnd24());
            cyc(1, rnd24());
        end
    endtask

    task automatic long_reset(input int cycles);
        #2 rst_n = 0;
        #1 sample();
        valid_in <= $urandom; data_in <= rnd24();
        repeat (cycles) @(posedge clk);
        if ($urandom_range(0, 1)) rst_n <= 1;
        else begin @(negedge clk); #2 rst_n = 1; #1 sample(); @(posedge clk); end
    endtask

    task automatic pulse_reset();
        @(negedge clk); #1 rst_n = 0; #1 sample(); #1 rst_n = 1;
        @(posedge clk);
    endtask

    initial begin
        rst_n = 0; valid_in = 0; data_in = 0;
        repeat (3) @(posedge clk);
        rst_n <= 1;
        // recognisable data at full rate: 0x010101, 0x020202, ...
        for (int i = 1; i <= 48; i++) cyc(1, {i[7:0], i[7:0], i[7:0]});
        cyc(0, 24'hFFFFFF); cyc(0, 0);
        // all-ones / all-zeros words
        for (int i = 0; i < 16; i++) cyc(1, 24'hFFFFFF);
        for (int i = 0; i < 16; i++) cyc(1, (i % 2) ? 24'hFFFFFF : 24'h000000);
        // random gaps
        inputs(64, 3);
        // resets in the middle of a 128-bit word and of the 16-input period
        inputs(3, 0); long_reset(2); inputs(20, 1);
        inputs(5, 0); pulse_reset(); inputs(16, 0);
        inputs(6, 0); pulse_reset(); inputs(16, 0);          // pulse while valid_out is high
        inputs(13, 0); long_reset(1); inputs(32, 2);
        // random traffic
        for (int n = 0; n < 150; n++) begin
            int r;
            r = $urandom_range(0, 99);
            if (r < 45) inputs($urandom_range(1, 20), 0);
            else if (r < 85) inputs($urandom_range(1, 20), $urandom_range(1, 4));
            else if (r < 92) repeat ($urandom_range(1, 6)) cyc(0, rnd24());
            else if (r < 96) pulse_reset();
            else long_reset($urandom_range(1, 3));
        end
        repeat (4) cyc(0, 0);
        @(negedge clk);
        #1 $finish;
    end

    final begin
        if (e_v) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "valid_out", e_v, et_v);
        else $display("Hint: Output '%s' has no mismatches.", "valid_out");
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
