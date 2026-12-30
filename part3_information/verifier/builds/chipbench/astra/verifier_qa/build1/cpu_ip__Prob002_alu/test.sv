`timescale 1ns/1ps
module tb;
  reg [31:0] SrcA=0;
  reg [31:0] SrcB=0;
  reg [3:0] Operation=0;
  wire [31:0] ALUResult_ref;
  wire [31:0] ALUResult_dut;
  integer errors=0, samples=0;
  integer i,j,k;
  reg [31:0] seed=32'h58ab1e37;
  function automatic [31:0] rng;
    begin seed=seed^(seed<<13); seed=seed^(seed>>17); seed=seed^(seed<<5); rng=seed; end
  endfunction
  // Only X bits in the reference are wildcards; Z must match exactly.
  function automatic same(input [255:0] a,b, input integer n);
    integer bitno;
    begin same=1; for(bitno=0;bitno<n;bitno=bitno+1)
      if(a[bitno] !== 1'bx && a[bitno] !== b[bitno]) same=0;
    end
  endfunction

function automatic [31:0] edge_value(input integer n);
 case(n)
 0:edge_value=0; 1:edge_value=1; 2:edge_value=32'hffffffff; 3:edge_value=32'h80000000;
 4:edge_value=32'h7fffffff; 5:edge_value=31; 6:edge_value=32; 7:edge_value=33;
 8:edge_value=32'haaaaaaaa; 9:edge_value=32'h55555555; 10:edge_value=32'h80000001;
 default:edge_value=32'hfffffffe;
 endcase
endfunction

  RefModule ref_inst(.SrcA(SrcA), .SrcB(SrcB), .Operation(Operation), .ALUResult(ALUResult_ref));
  TopModule dut_inst(.SrcA(SrcA), .SrcB(SrcB), .Operation(Operation), .ALUResult(ALUResult_dut));


  task check;
    begin
      samples=samples+1;
      if (!same(ALUResult_ref, ALUResult_dut, 32)) begin
        errors=errors+1;
        if(errors<=8) $display("Mismatch at %0t", $time);
      end
      
    end
  endtask


  initial begin


for(i=0;i<16;i=i+1) if(i!=11) begin
 Operation=i;
 for(j=0;j<12;j=j+1) for(k=0;k<12;k=k+1) begin SrcA=edge_value(j); SrcB=edge_value(k); #2; check; end
 for(j=0;j<32;j=j+1) begin SrcA=32'h81234567; SrcB=32'hffffffe0|j; #2; check; end
 repeat(500) begin SrcA=rng(); SrcB=(rng()%4==0)?SrcA:rng(); #2; check; end
end

    #12; $finish;
  end
  final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
