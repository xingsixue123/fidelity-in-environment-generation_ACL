`timescale 1ns/1ps
`default_nettype wire
module tb;
  reg clk = 0;
  always #5 clk = ~clk;

  reg [1:0] d0, d1, d2, d3, sel;
  wire [1:0] mux_out_ref, mux_out_dut;

  RefModule u_ref (.d0(d0), .d1(d1), .d2(d2), .d3(d3), .sel(sel), .mux_out(mux_out_ref));
  TopModule u_dut (.d0(d0), .d1(d1), .d2(d2), .d3(d3), .sel(sel), .mux_out(mux_out_dut));

  integer errors = 0, samples = 0;
  reg chk_en = 0;
  task automatic compare;
    if (chk_en) begin
      samples++;
      if (mux_out_ref !== mux_out_dut) begin
        errors++;
        if (errors <= 10) $display("MISMATCH t=%0t sel=%b d=%b %b %b %b ref=%b dut=%b", $time, sel, d3, d2, d1, d0, mux_out_ref, mux_out_dut);
      end
    end
  endtask
  // purely combinational: sample 3 ns after every input change and again just before the next change
  task automatic apply(input [1:0] a, input [1:0] b, input [1:0] c, input [1:0] d, input [1:0] s);
    begin
      d0 = a; d1 = b; d2 = c; d3 = d; sel = s;
      #3 compare;
      #6 compare;
      #1;
    end
  endtask

  initial begin
    d0 = 0; d1 = 0; d2 = 0; d3 = 0; sel = 0;
    #1 chk_en = 1;
    // the documented example: d0..d3 = 11,10,01,00 and sel sweeping 00..11
    for (int s = 0; s < 4; s++) apply(2'b11, 2'b10, 2'b01, 2'b00, s[1:0]);
    // exhaustive: every sel with every combination of all four 2-bit data inputs (4^5 = 1024 vectors)
    for (int v = 0; v < 1024; v++) apply(v[1:0], v[3:2], v[5:4], v[7:6], v[9:8]);
    // random extras
    for (int k = 0; k < 500; k++) apply($urandom, $urandom, $urandom, $urandom, $urandom);
    $finish;
  end

  final $display("Mismatches: %0d in %0d samples", errors, samples);
  initial begin #50_000_000; $display("TIMEOUT"); $finish; end
endmodule
