`timescale 1ns/1ps
module tb;
    reg [1:0] d0, d1, d2, d3, sel;
    wire [1:0] ref_out, dut_out;
    integer errors = 0, samples = 0, i;

    RefModule refmod(.d0(d0), .d1(d1), .d2(d2), .d3(d3), .sel(sel), .mux_out(ref_out));
    TopModule dut(.d0(d0), .d1(d1), .d2(d2), .d3(d3), .sel(sel), .mux_out(dut_out));

    task check;
        begin
            samples = samples + 1;
            if (dut_out !== ref_out) begin
                if (errors < 5) $display("MISMATCH at %0t: sel=%b ref=%b dut=%b", $time, sel, ref_out, dut_out);
                errors = errors + 1;
            end
        end
    endtask

    initial begin
        d0 = 2'b11; d1 = 2'b10; d2 = 2'b01; d3 = 2'b00; sel = 0;
        for (i = 0; i < 4; i = i + 1) begin
            sel = i; #1; check;
        end
        for (i = 0; i < 200; i = i + 1) begin
            d0 = $urandom; d1 = $urandom; d2 = $urandom; d3 = $urandom; sel = $urandom;
            #1; check;
        end
        $finish;
    end

    final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
