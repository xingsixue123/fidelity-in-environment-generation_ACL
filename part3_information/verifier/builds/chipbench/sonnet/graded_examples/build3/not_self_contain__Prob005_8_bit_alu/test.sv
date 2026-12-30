`timescale 1ns/1ps
// Exhaustive testbench for the combinational 8-bit ALU: all 2^18 input combinations are
// applied and compared (twice each, 1 ns after the change and again just before the next change),
// followed by random "change one input at a time" sequences with different settle delays.
module tb;
  reg  [7:0] in_A;
  reg  [7:0] in_B;
  reg  [1:0] in_operation;
  wire [7:0] out_c_ref, out_c_dut;

  RefModule u_ref (.in_A(in_A), .in_B(in_B), .in_operation(in_operation), .out_c(out_c_ref));
  TopModule u_dut (.in_A(in_A), .in_B(in_B), .in_operation(in_operation), .out_c(out_c_dut));

  integer errors  = 0;
  integer samples = 0;

  task automatic check;
    begin
      samples = samples + 1;
      if (out_c_dut !== out_c_ref) begin
        errors = errors + 1;
        if (errors <= 10)
          $display("MISMATCH t=%0t A=%h B=%h op=%b ref=%h dut=%h", $time, in_A, in_B, in_operation, out_c_ref, out_c_dut);
      end
    end
  endtask

  integer ia, ib, io, k;
  reg [31:0] seed = 32'hA5A5_1234;
  reg [31:0] rnd;

  initial begin
    in_A = 8'h00; in_B = 8'h00; in_operation = 2'b00;
    #2; check;
    // exhaustive sweep (operation fastest-changing)
    for (ia = 0; ia < 256; ia = ia + 1)
      for (ib = 0; ib < 256; ib = ib + 1)
        for (io = 0; io < 4; io = io + 1) begin
          in_A = ia[7:0]; in_B = ib[7:0]; in_operation = io[1:0];
          #1; check;
          #1; check;
        end
    // exhaustive sweep in the opposite order: B fastest, then A, op slowest (different transitions)
    for (io = 3; io >= 0; io = io - 1)
      for (ia = 255; ia >= 0; ia = ia - 1)
        for (ib = 0; ib < 256; ib = ib + 17) begin
          in_A = ia[7:0]; in_B = ib[7:0]; in_operation = io[1:0];
          #1; check;
        end
    // random single-input changes with various settle times
    for (k = 0; k < 20000; k = k + 1) begin
      rnd = $random(seed);
      case (rnd[1:0])
        2'd0: in_A = rnd[15:8];
        2'd1: in_B = rnd[23:16];
        2'd2: in_operation = rnd[27:26];
        2'd3: begin in_A = rnd[15:8]; in_B = rnd[23:16]; in_operation = rnd[31:30]; end
      endcase
      #(1 + rnd[5:4]); check;
    end
    // corner values
    for (io = 0; io < 4; io = io + 1) begin
      in_operation = io[1:0];
      in_A = 8'hFF; in_B = 8'hFF; #1; check;
      in_A = 8'h00; in_B = 8'h00; #1; check;
      in_A = 8'h80; in_B = 8'h80; #1; check;
      in_A = 8'hFF; in_B = 8'h01; #1; check;
      in_A = 8'h7F; in_B = 8'h01; #1; check;
      in_A = 8'h00; in_B = 8'hFF; #1; check;
    end
    #2;
    $finish;
  end

  initial begin
    #5_000_000;
    $display("TIMEOUT");
    $finish;
  end

  final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
