`timescale 1ns/1ps
module tb;
  reg [1:0] d0, d1, d2, d3, sel;
  wire [1:0] ref_out, dut_out;
  integer errors = 0, samples = 0;
  integer i;

  RefModule r(.d0(d0), .d1(d1), .d2(d2), .d3(d3), .sel(sel), .mux_out(ref_out));
  TopModule d(.d0(d0), .d1(d1), .d2(d2), .d3(d3), .sel(sel), .mux_out(dut_out));

  task automatic chk;
    begin
      samples = samples + 1;
      if (ref_out !== dut_out) begin
        if (errors < 10) $display("MISMATCH at %0t: sel=%0d d=%0d,%0d,%0d,%0d ref=%0d dut=%0d",
                                  $time, sel, d0, d1, d2, d3, ref_out, dut_out);
        errors = errors + 1;
      end
    end
  endtask

  initial begin
    d0 = 0; d1 = 0; d2 = 0; d3 = 0; sel = 0;
    #1; chk;
    for (i = 0; i < 4; i = i + 1) begin
      sel = i[1:0]; d0 = 2'b11; d1 = 2'b10; d2 = 2'b01; d3 = 2'b00;
      #1; chk;
    end
    for (i = 0; i < 2000; i = i + 1) begin
      d0 = $urandom; d1 = $urandom; d2 = $urandom; d3 = $urandom; sel = $urandom;
      #1; chk;
    end
    $finish;
  end

  final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
