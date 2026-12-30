`timescale 1ns/1ps
module tb;
  reg [7:0] A;
  wire [15:0] B_ref;
  wire [15:0] B_dut;
    integer i;
  integer errors = 0;
  integer samples = 0;
  time first_error = 0;
  task check;
    begin
      if (B_ref !== B_dut) begin
        errors = errors + 1;
        if (errors == 1) first_error = $time;
      end
      samples = samples + 1;
    end
  endtask
  RefModule gold (.A(A), .B(B_ref));
  TopModule dut (.A(A), .B(B_dut));
  initial begin
    A = 8'd0;
    for (i=0;i<256;i=i+1) begin A=i[7:0]; #1 check; end
    $finish;
  end
  final begin
    if (errors != 0) $display("Hint: first mismatch at %0t", first_error);
    $display("Mismatches: %0d in %0d samples", errors, samples);
  end
  initial begin
    #50000;
    $display("TIMEOUT");
    $finish;
  end
endmodule
