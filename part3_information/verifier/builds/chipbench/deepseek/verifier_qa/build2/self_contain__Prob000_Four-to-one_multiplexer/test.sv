`timescale 1 ps/1 ps

module tb();
    reg clk = 0;
    initial forever #5 clk = ~clk;

    logic [1:0] d0, d1, d2, d3, sel;
    logic [1:0] mux_out_ref, mux_out_dut;
    integer errors = 0;
    integer samples = 0;

    RefModule r(.d0(d0), .d1(d1), .d2(d2), .d3(d3), .sel(sel), .mux_out(mux_out_ref));
    TopModule d(.d0(d0), .d1(d1), .d2(d2), .d3(d3), .sel(sel), .mux_out(mux_out_dut));

    always @(posedge clk, negedge clk) begin
        samples = samples + 1;
        if (!(mux_out_ref === (mux_out_ref ^ mux_out_dut ^ mux_out_ref))) errors = errors + 1;
    end

    initial begin
        d0 = 0; d1 = 0; d2 = 0; d3 = 0; sel = 0;
        repeat (400) begin
            @(posedge clk);
            d0 <= $urandom;
            d1 <= $urandom;
            d2 <= $urandom;
            d3 <= $urandom;
            sel <= $urandom;
        end
        @(posedge clk); #1;
        $finish;
    end

    final begin
        $display("Mismatches: %0d in %0d samples", errors, samples);
    end
endmodule
