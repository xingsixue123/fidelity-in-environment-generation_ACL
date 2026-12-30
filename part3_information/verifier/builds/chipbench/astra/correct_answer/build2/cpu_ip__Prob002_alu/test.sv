`timescale 1ns/1ps
module tb;
  reg [31:0] SrcA = 0;
  reg [31:0] SrcB = 0;
  reg [3:0] Operation = 0;
  wire [31:0] ALUResult_ref, ALUResult_dut;
  integer errors=0, samples=0;
  reg checking=0, done=0;
  integer i,j,k,n;
  reg [31:0] seed=32'h3c6ef372;
  function [31:0] rng;
    input dummy;
    begin seed=seed^(seed<<13); seed=seed^(seed>>17); seed=seed^(seed<<5); rng=seed; end
  endfunction
  RefModule oracle (.SrcA(SrcA), .SrcB(SrcB), .Operation(Operation), .ALUResult(ALUResult_ref));
  TopModule dut (.SrcA(SrcA), .SrcB(SrcB), .Operation(Operation), .ALUResult(ALUResult_dut));
  task check;
    reg bad;
    begin
      if(checking) begin
        samples=samples+1; bad=0;
        if ((1) && (ALUResult_dut !== ALUResult_ref)) begin
          bad=1;
          if(errors<8) $display("ALUResult at %0t: expected %h, got %h", $time, ALUResult_ref, ALUResult_dut);
        end
        if(bad) errors=errors+1;
      end
    end
  endtask
  task tick; begin #2; check(); end endtask
function [31:0] edgeval(input integer x);
 case(x) 0:edgeval=0;1:edgeval=1;2:edgeval=32'hffffffff;3:edgeval=32'h80000000;
 4:edgeval=32'h7fffffff;5:edgeval=32'h80000001;6:edgeval=31;7:edgeval=32;8:edgeval=33;
 9:edgeval=32'h55555555;10:edgeval=32'haaaaaaaa;11:edgeval=32'hffff0000;endcase
endfunction
  initial begin
    checking=1;
    for(i=0;i<16;i=i+1) if(i!=11) begin
      Operation=i;
      for(j=0;j<12;j=j+1) for(k=0;k<12;k=k+1) begin SrcA=edgeval(j); SrcB=edgeval(k); tick(); end
      for(j=0;j<32;j=j+1) begin SrcA=32'h80000001; SrcB=j; tick(); SrcB=32'hffffffe0|j; tick(); end
      for(j=0;j<300;j=j+1) begin SrcA=rng(0); SrcB=(j%4==0)?SrcA:rng(0); tick(); end
    end
    done=1; $finish;
  end
  initial begin #10000000; $display("TIMEOUT"); $finish; end
  final begin
    if(!done) errors=errors+1;
    $display("Mismatches: %0d in %0d samples", errors, samples);
  end
endmodule
