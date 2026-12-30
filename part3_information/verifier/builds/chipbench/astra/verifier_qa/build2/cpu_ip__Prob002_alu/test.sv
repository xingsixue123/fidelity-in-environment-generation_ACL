`timescale 1ns/1ps
module tb;
logic [31:0] SrcA = 0;
logic [31:0] SrcB = 0;
logic [3:0] Operation = 0;
wire [31:0] ALUResult_ref;
wire [31:0] ALUResult_dut;
integer errors=0, samples=0;
integer i,j,k;
reg [31:0] rng=32'h6d2b79f5;
function automatic [31:0] random_word;
    begin
        rng=rng^(rng<<13); rng=rng^(rng>>17); rng=rng^(rng<<5);
        random_word=rng;
    end
endfunction
// Reference X bits are unconstrained; known bits (including Z) must match.
function automatic same(input integer width, input [255:0] expected, actual);
    integer b;
    begin
        same=1;
        for(b=0;b<width;b=b+1)
            if(expected[b] !== 1'bx && expected[b] !== actual[b]) same=0;
    end
endfunction
RefModule reference(.SrcA(SrcA), .SrcB(SrcB), .Operation(Operation), .ALUResult(ALUResult_ref));
TopModule dut(.SrcA(SrcA), .SrcB(SrcB), .Operation(Operation), .ALUResult(ALUResult_dut));



task check;
    begin
        samples=samples+1;
        if ((!same(32, ALUResult_ref, ALUResult_dut))) begin
            errors=errors+1;
            if(errors<=5) $display("Mismatch at %0t",$time);
        end
    end
endtask

task step; begin #2; check; end endtask

initial begin
    
    
    
for(k=0;k<16;k=k+1) if(k!=11) begin
 Operation=k;
 for(i=0;i<36;i=i+1) for(j=0;j<36;j=j+1) begin
   SrcA=(i<32)?(32'b1<<i):(i==32?0:i==33?32'hffffffff:i==34?32'h7fffffff:32'h80000001);
   SrcB=(j<32)?j:(j==32?SrcA:j==33?32'hffffffff:j==34?32'h80000000:32'h7fffffff);
   step;
 end
 repeat(200) begin SrcA=random_word(); SrcB=random_word(); step; end
end

    $finish;
end
final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule

