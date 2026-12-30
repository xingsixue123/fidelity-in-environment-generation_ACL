`timescale 1ns/1ps

module tb;
    reg clk = 0;
    always #5 clk = ~clk;

    reg [1:0] d0, d1, d2, d3, sel;
    wire [1:0] mux_out_ref, mux_out_dut;
    integer errors = 0, samples = 0, i, s;

    RefModule r(.d0(d0), .d1(d1), .d2(d2), .d3(d3), .sel(sel), .mux_out(mux_out_ref));
    TopModule d(.d0(d0), .d1(d1), .d2(d2), .d3(d3), .sel(sel), .mux_out(mux_out_dut));

    task automatic check;
        begin
            samples = samples + 1;
            if (mux_out_ref !== mux_out_dut) errors = errors + 1;
        end
    endtask

    always @(posedge clk) begin
        #1;
        check;
    end

    initial begin
        d0 = 0; d1 = 0; d2 = 0; d3 = 0; sel = 0;
        for (s = 0; s < 4; s = s + 1) begin
            for (i = 0; i < 256; i = i + 1) begin
                @(negedge clk);
                {d3, d2, d1, d0} = i[7:0];
                sel = s[1:0];
            end
        end
        @(negedge clk);
        $finish;
    end

    final begin
        $display("Mismatches: %0d in %0d samples", errors, samples);
    end
endmodule
