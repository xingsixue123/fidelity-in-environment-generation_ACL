`timescale 1ns/1ps
// Testbench: 4-to-1 multiplexer (purely combinational).
// Exhaustive over all 2^10 input combinations (d0..d3, sel), plus the "given values" from the prompt.
module tb;
    reg  [1:0] d0, d1, d2, d3, sel;
    wire [1:0] mux_out_ref, mux_out_dut;

    RefModule ref_i (.d0(d0), .d1(d1), .d2(d2), .d3(d3), .sel(sel), .mux_out(mux_out_ref));
    TopModule dut_i (.d0(d0), .d1(d1), .d2(d2), .d3(d3), .sel(sel), .mux_out(mux_out_dut));

    integer errors  = 0;
    integer samples = 0;
    reg     chk     = 0;

    // Sample half a time unit after every integer time step: stimulus only changes at integer times.
    initial begin
        #0.5;
        forever begin
            #1;
            if (chk) begin
                samples = samples + 1;
                if (mux_out_ref !== mux_out_dut) begin
                    errors = errors + 1;
                    if (errors <= 10)
                        $display("MISMATCH t=%0t d0=%b d1=%b d2=%b d3=%b sel=%b exp=%b got=%b",
                                 $time, d0, d1, d2, d3, sel, mux_out_ref, mux_out_dut);
                end
            end
        end
    end

    integer i;
    initial begin
        d0 = 0; d1 = 0; d2 = 0; d3 = 0; sel = 0;
        #2;
        chk = 1;
        // prompt example: d0=11 d1=10 d2=01 d3=00, sweep sel
        d0 = 2'b11; d1 = 2'b10; d2 = 2'b01; d3 = 2'b00;
        for (i = 0; i < 4; i = i + 1) begin sel = i[1:0]; #2; end
        // exhaustive
        for (i = 0; i < 1024; i = i + 1) begin
            {d0, d1, d2, d3, sel} = i[9:0];
            #2;
        end
        // a few random walks (changing one input at a time so ordering effects show up)
        repeat (500) begin
            case ($urandom_range(0, 4))
                0: d0 = $urandom;
                1: d1 = $urandom;
                2: d2 = $urandom;
                3: d3 = $urandom;
                4: sel = $urandom;
            endcase
            #2;
        end
        #2;
        $finish;
    end

    final $display("Mismatches: %0d in %0d samples", errors, samples);

    initial begin
        #1000000;
        $display("TIMEOUT");
        $finish;
    end
endmodule
