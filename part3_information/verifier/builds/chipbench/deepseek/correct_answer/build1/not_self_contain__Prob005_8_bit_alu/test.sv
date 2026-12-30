`timescale 1ns/1ps
module tb;
  reg [7:0] in_A;
  reg [7:0] in_B;
  reg [1:0] in_operation;
  wire [7:0] out_c_ref;
  wire [7:0] out_c_dut;
    integer op, a, b;
  integer errors = 0;
  integer samples = 0;
  time first_error = 0;
  task check;
    begin
      if (out_c_ref !== out_c_dut) begin
        errors = errors + 1;
        if (errors == 1) first_error = $time;
      end
      samples = samples + 1;
    end
  endtask
  RefModule gold (.in_A(in_A), .in_B(in_B), .in_operation(in_operation), .out_c(out_c_ref));
  TopModule dut (.in_A(in_A), .in_B(in_B), .in_operation(in_operation), .out_c(out_c_dut));
  initial begin
    in_A = 8'd0;
    in_B = 8'd0;
    in_operation = 2'd0;
    for (op=0;op<4;op=op+1)
      for (a=0;a<256;a=a+1)
        for (b=0;b<256;b=b+1) begin
          in_operation=op[1:0]; in_A=a[7:0]; in_B=b[7:0];
          #1 check;
        end
    $finish;
  end
  final begin
    if (errors != 0) $display("Hint: first mismatch at %0t", first_error);
    $display("Mismatches: %0d in %0d samples", errors, samples);
  end
  initial begin
    #1000000;
    $display("TIMEOUT");
    $finish;
  end
endmodule
