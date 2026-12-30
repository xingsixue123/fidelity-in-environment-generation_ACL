`timescale 1ps/1ps
module tb;
  reg A,B,Ci; logic D_ref,D_dut,Co_ref,Co_dut; integer errors=0,samples=0,i;
  RefModule u_ref(.A,.B,.Ci,.D(D_ref),.Co(Co_ref)); TopModule dut(.A,.B,.Ci,.D(D_dut),.Co(Co_dut));
  initial begin
    for(i=0;i<8;i++) begin
      {A,B,Ci}=i[2:0]; #1 samples++;
      if(D_dut!==D_ref||Co_dut!==Co_ref) errors++;
    end
    #1 $finish;
  end
  initial begin #1000 $display("TIMEOUT"); $finish; end
  final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
