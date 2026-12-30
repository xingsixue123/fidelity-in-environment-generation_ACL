`timescale 1ns/1ps
// Exhaustive test of the 8-bit ALU: all 2^18 combinations of {in_operation, in_A, in_B} are applied (two vectors per
// clock cycle, at posedge+1 and posedge+6, in a scrambled order), followed by directed corner cases and random vectors.
// The helper modules (bit_8_AND, bit_8_OR, bit_8_ADDER, mux_2X1) belong to the candidate's own file and are NOT defined here.
module tb;
  reg clk = 0;
  always #5 clk = ~clk;              // posedges at 5, 15, 25, ...

  reg  [7:0] in_A, in_B;
  reg  [1:0] in_operation;
  wire [7:0] r_c, d_c;

  RefModule rm  (.in_A(in_A), .in_B(in_B), .in_operation(in_operation), .out_c(r_c));
  TopModule dut (.in_A(in_A), .in_B(in_B), .in_operation(in_operation), .out_c(d_c));

  integer errors = 0, samples = 0;
  reg chk_en = 0;

  task check;
    begin
      if (chk_en) begin
        samples = samples + 1;
        if (r_c !== d_c) begin
          errors = errors + 1;
          if (errors <= 10)
            $display("ERR t=%0t op=%b A=%h B=%h ref=%h dut=%h", $time, in_operation, in_A, in_B, r_c, d_c);
        end
      end
    end
  endtask

  always @(posedge clk) begin
    #4 check();
    #5 check();
  end

  task apply(input [17:0] v);
    begin
      {in_operation, in_A, in_B} = v;
    end
  endtask

  // one clock cycle carrying two vectors: v1 at posedge+1 (compared at +4), v2 at posedge+6 (compared at +9)
  task cyc2(input [17:0] v1, input [17:0] v2);
    begin
      apply(v1);
      #5 apply(v2);
      @(posedge clk); #1;
    end
  endtask

  function [17:0] scramble(input integer n);   // bijection on [0, 2^18)
    reg [35:0] t;
    begin
      t = n * 36'd160173 + 36'd77777;           // 160173 is odd
      scramble = t[17:0];
    end
  endfunction

  function [7:0] corner(input integer k);
    case (k)
      0: corner = 8'h00;  1: corner = 8'h01;  2: corner = 8'h7F;  3: corner = 8'h80;
      4: corner = 8'h81;  5: corner = 8'hFE;  6: corner = 8'hFF;  7: corner = 8'h55;
      8: corner = 8'hAA;  9: corner = 8'h0F; 10: corner = 8'hF0; default: corner = 8'h02;
    endcase
  endfunction

  integer i, j, o, n;
  initial begin
    #1 apply(18'd0);                // X -> value change event
    @(posedge clk); #1;
    chk_en = 1;
    // --- exhaustive: every {op, A, B} exactly once
    for (i = 0; i < 131072; i = i + 1)
      cyc2(scramble(2 * i), scramble(2 * i + 1));
    // --- directed: every operation x all corner pairs, plus B = ~A / B = A / carry-chain patterns
    for (o = 0; o < 4; o = o + 1)
      for (i = 0; i < 12; i = i + 1)
        for (j = 0; j < 12; j = j + 1)
          cyc2({o[1:0], corner(i), corner(j)}, {o[1:0] ^ 2'b01, corner(j), corner(i)});
    for (i = 0; i < 256; i = i + 1)
      for (o = 0; o < 4; o = o + 1)
        cyc2({o[1:0], i[7:0], ~i[7:0]}, {o[1:0], i[7:0], i[7:0]});
    // --- operation toggling with fixed operands (only the opcode changes)
    for (i = 0; i < 2000; i = i + 1) begin
      n = $urandom;
      apply({2'b00, n[15:8], n[7:0]});
      #5 apply({n[17:16], n[15:8], n[7:0]});
      @(posedge clk); #1;
    end
    // --- random
    for (i = 0; i < 20000; i = i + 1) begin
      n = $urandom;
      cyc2(n[17:0], $urandom);
    end
    @(posedge clk); #1;
    @(posedge clk); #1;
    $finish;
  end

  final $display("Mismatches: %0d in %0d samples", errors, samples);

  initial begin
    #100000000;
    $display("TIMEOUT");
    $finish;
  end
endmodule
