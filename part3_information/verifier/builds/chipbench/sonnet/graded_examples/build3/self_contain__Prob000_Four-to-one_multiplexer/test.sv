`timescale 1ns/1ps
// Combinational 4-to-1 mux, 2-bit data.  Input space = 2^10, applied exhaustively (several
// orders: natural, reverse, pseudo-random) so that output transitions between all kinds of
// input changes are exercised.  Outputs are compared 1 ns and 3 ns after every input change.
module tb;
  reg  [1:0] d0, d1, d2, d3, sel;
  wire [1:0] y_ref, y_dut;

  RefModule u_ref (.d0(d0), .d1(d1), .d2(d2), .d3(d3), .sel(sel), .mux_out(y_ref));
  TopModule u_dut (.d0(d0), .d1(d1), .d2(d2), .d3(d3), .sel(sel), .mux_out(y_dut));

  integer errors  = 0;
  integer samples = 0;

  task automatic check;
    begin
      samples = samples + 1;
      if (y_ref !== y_dut) begin
        errors = errors + 1;
        if (errors <= 10)
          $display("MISMATCH t=%0t d0=%b d1=%b d2=%b d3=%b sel=%b ref=%b dut=%b",
                   $time, d0, d1, d2, d3, sel, y_ref, y_dut);
      end
    end
  endtask

  task automatic apply(input [9:0] v);
    begin
      {d0, d1, d2, d3, sel} = v;
      #1 check;
      #2 check;
    end
  endtask

  integer i;
  reg [31:0] seed = 32'h0bad_cafe;
  initial begin
    // directed: values given in the prompt, walking sel 00,01,10,11
    {d0, d1, d2, d3, sel} = {2'b11, 2'b10, 2'b01, 2'b00, 2'b00};
    #1 check;
    apply({2'b11, 2'b10, 2'b01, 2'b00, 2'b00});
    apply({2'b11, 2'b10, 2'b01, 2'b00, 2'b01});
    apply({2'b11, 2'b10, 2'b01, 2'b00, 2'b10});
    apply({2'b11, 2'b10, 2'b01, 2'b00, 2'b11});
    // exhaustive, natural order
    for (i = 0; i < 1024; i = i + 1) apply(i[9:0]);
    // exhaustive, reverse order
    for (i = 1023; i >= 0; i = i - 1) apply(i[9:0]);
    // random order (many transitions)
    for (i = 0; i < 4000; i = i + 1) apply($random(seed));
    // same inputs applied twice, and data toggling while sel is held
    for (i = 0; i < 64; i = i + 1) begin
      apply({i[5:0], 4'b0000} | {6'b0, i[1:0], 2'b00}); apply({i[5:0], 4'b0000} | {6'b0, i[1:0], 2'b00});
    end
    #5 $finish;
  end

  initial begin #50_000_000; $display("TIMEOUT"); $finish; end

  final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
