`timescale 1ns/1ps
// Testbench for the 2-bit 4-to-1 multiplexer.
// Per cycle (relative to posedge clk): +2 sample A, +3 stimulus update, +7 sample B.
// All 1024 input combinations are applied exhaustively, then a pseudo-random section.
module tb;
    reg clk = 1'b0;
    always #5 clk = ~clk;

    reg  [1:0] d0, d1, d2, d3, sel;
    wire [1:0] y_ref, y_dut;

    RefModule ref_i (.d0(d0), .d1(d1), .d2(d2), .d3(d3), .sel(sel), .mux_out(y_ref));
    TopModule dut_i (.d0(d0), .d1(d1), .d2(d2), .d3(d3), .sel(sel), .mux_out(y_dut));

    integer errors  = 0;
    integer samples = 0;
    reg     chk_en  = 1'b0;

    task automatic check;
        begin
            if (chk_en) begin
                samples = samples + 1;
                if (y_ref !== y_dut) begin
                    errors = errors + 1;
                    if (errors <= 10)
                        $display("MISMATCH t=%0t d0=%b d1=%b d2=%b d3=%b sel=%b ref=%b dut=%b",
                                 $time, d0, d1, d2, d3, sel, y_ref, y_dut);
                end
            end
        end
    endtask

    always @(posedge clk) begin #2; check; end
    always @(negedge clk) begin #2; check; end
    // extra check shortly after every input change (purely combinational response)
    always @(d0 or d1 or d2 or d3 or sel) begin #1; check; end

    function automatic [31:0] xs32(input [31:0] s);
        reg [31:0] x;
        begin
            x = s; x = x ^ (x << 13); x = x ^ (x >> 17); x = x ^ (x << 5);
            xs32 = x;
        end
    endfunction

    reg [31:0] seed = 32'hC0FFEE11;
    integer v;
    initial begin
        d0 = 2'b11; d1 = 2'b10; d2 = 2'b01; d3 = 2'b00; sel = 2'b00;   // the example from the prompt
        @(posedge clk); #3;
        chk_en = 1'b1;
        // example waveform of the prompt: sel 00 -> 01 -> 10 -> 11
        sel = 2'b01; @(posedge clk); #3;
        sel = 2'b10; @(posedge clk); #3;
        sel = 2'b11; @(posedge clk); #3;
        // exhaustive
        for (v = 0; v < 1024; v = v + 1) begin
            d0 = v[1:0]; d1 = v[3:2]; d2 = v[5:4]; d3 = v[7:6]; sel = v[9:8];
            @(posedge clk); #3;
        end
        // exhaustive in reverse order (changes every input at once between consecutive vectors)
        for (v = 1023; v >= 0; v = v - 1) begin
            d0 = v[9:8]; d1 = v[7:6]; d2 = v[5:4]; d3 = v[3:2]; sel = v[1:0];
            @(posedge clk); #3;
        end
        // random
        repeat (400) begin
            seed = xs32(seed);
            d0 = seed[1:0]; d1 = seed[3:2]; d2 = seed[5:4]; d3 = seed[7:6]; sel = seed[9:8];
            @(posedge clk); #3;
        end
        // change only sel, with all data distinct
        d0 = 2'b00; d1 = 2'b01; d2 = 2'b10; d3 = 2'b11;
        repeat (3) begin
            for (v = 0; v < 4; v = v + 1) begin sel = v[1:0]; @(posedge clk); #3; end
        end
        @(posedge clk); #3;
        $finish;
    end

    final begin
        $display("Mismatches: %0d in %0d samples", errors, samples);
    end

    initial begin
        #5000000;
        $display("TIMEOUT");
        $finish;
    end
endmodule
