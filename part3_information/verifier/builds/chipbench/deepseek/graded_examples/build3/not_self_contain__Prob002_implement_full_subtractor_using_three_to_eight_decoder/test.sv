`timescale 1ns/1ps
module tb;
  reg A, B, Ci;
  wire r_D, r_Co, d_D, d_Co;
  integer errors = 0, samples = 0;
  integer i;

  RefModule r(.A(A), .B(B), .Ci(Ci), .D(r_D), .Co(r_Co));
  TopModule d(.A(A), .B(B), .Ci(Ci), .D(d_D), .Co(d_Co));

  task automatic chk;
    begin
      samples = samples + 1;
      if (r_D !== d_D || r_Co !== d_Co) begin
        if (errors < 10) $display("MISMATCH at %0t: A=%b B=%b Ci=%b ref=%b/%b dut=%b/%b",
                                  $time, A, B, Ci, r_D, r_Co, d_D, d_Co);
        errors = errors + 1;
      end
    end
  endtask

  initial begin
    for (i = 0; i < 8; i = i + 1) begin
      {A, B, Ci} = i[2:0];
      #1; chk;
    end
    $finish;
  end

  final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
