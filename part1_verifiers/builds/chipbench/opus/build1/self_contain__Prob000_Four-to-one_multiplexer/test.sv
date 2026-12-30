`timescale 1 ps/1 ps

module tb();
    reg clk = 1'b0;
    initial forever #5 clk = ~clk;

    logic [1:0] d0;
    logic [1:0] d1;
    logic [1:0] d2;
    logic [1:0] d3;
    logic [1:0] sel;
    wire  [1:0] mux_out_ref;
    wire  [1:0] mux_out_dut;

    reg chk_en = 1'b1;   // sampling enable (stimulus may clear it, e.g. while an unspecified-type reset is active)
    integer errors = 0, samples = 0;
    integer err_mux_out = 0, errt_mux_out = 0;

    RefModule  good1 (
        .d0(d0),
        .d1(d1),
        .d2(d2),
        .d3(d3),
        .sel(sel),
        .mux_out(mux_out_ref) );

    TopModule  top_module1 (
        .d0(d0),
        .d1(d1),
        .d2(d2),
        .d3(d3),
        .sel(sel),
        .mux_out(mux_out_dut) );

    task automatic tb_sample;
        bit bad;
        bad = 1'b0;
        if (chk_en) begin
            samples = samples + 1;
            if (mux_out_ref !== (mux_out_ref ^ mux_out_dut ^ mux_out_ref)) begin   // reference X bits = don't care
                if (err_mux_out == 0) errt_mux_out = $time;
                err_mux_out = err_mux_out + 1;
                bad = 1'b1;
            end
            if (bad) errors = errors + 1;
        end
    endtask

    always @(posedge clk) begin #2 tb_sample; end
    always @(negedge clk) begin #2 tb_sample; end

    initial begin : stimulus

        integer i;
        d0 = 2'b11; d1 = 2'b10; d2 = 2'b01; d3 = 2'b00; sel = 0;
        // the example of the prompt: sel 00 -> 01 -> 10 -> 11
        for (i = 0; i < 4; i = i + 1) begin @(negedge clk); sel = i; end
        // exhaustive over all data / select values
        for (i = 0; i < 1024; i = i + 1) begin
            @(negedge clk);
            {sel, d3, d2, d1, d0} = i;
        end
        repeat (200) begin @(negedge clk); {sel, d3, d2, d1, d0} = $urandom; end
        @(negedge clk);
        #1 $finish;
    end

    final begin
        if (err_mux_out) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "mux_out", err_mux_out, errt_mux_out);
        else $display("Hint: Output '%s' has no mismatches.", "mux_out");
        $display("Hint: Total mismatched samples is %1d out of %1d samples\n", errors, samples);
        $display("Simulation finished at %0d ps", $time);
        $display("Mismatches: %1d in %1d samples", errors, samples);
    end

    initial begin
        #1000000
        $display("TIMEOUT");
        $finish();
    end

endmodule
