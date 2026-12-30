`timescale 1ns/1ps
module tb;
  reg [7:0] in_A, in_B;
  reg [1:0] in_operation;
  wire [7:0] ref_out, dut_out;
  integer errors = 0, samples = 0;
  integer i, op;

  RefModule r(.in_A(in_A), .in_B(in_B), .in_operation(in_operation), .out_c(ref_out));
  TopModule d(.in_A(in_A), .in_B(in_B), .in_operation(in_operation), .out_c(dut_out));

  task automatic chk;
    begin
      samples = samples + 1;
      if (ref_out !== dut_out) begin
        if (errors < 10) $display("MISMATCH at %0t: op=%b A=%h B=%h ref=%h dut=%h",
                                  $time, in_operation, in_A, in_B, ref_out, dut_out);
        errors = errors + 1;
      end
    end
  endtask

  initial begin
    for (op = 0; op < 4; op = op + 1) begin
      in_operation = op[1:0];
      in_A = 8'hff; in_B = 8'h00; #1; chk;
      in_A = 8'h80; in_B = 8'h80; #1; chk;
      in_A = 8'h55; in_B = 8'haa; #1; chk;
      for (i = 0; i < 5000; i = i + 1) begin
        in_A = $urandom; in_B = $urandom;
        #1; chk;
      end
    end
    $finish;
  end

  final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
