`timescale 1ns/1ps
module tb;
logic [1:0] ALUOp = 0;
logic [6:0] Funct7 = 0;
logic [2:0] Funct3 = 0;
wire [3:0] Operation_ref;
wire [3:0] Operation_dut;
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
RefModule reference(.ALUOp(ALUOp), .Funct7(Funct7), .Funct3(Funct3), .Operation(Operation_ref));
TopModule dut(.ALUOp(ALUOp), .Funct7(Funct7), .Funct3(Funct3), .Operation(Operation_dut));



task check;
    begin
        samples=samples+1;
        if ((!same(4, Operation_ref, Operation_dut))) begin
            errors=errors+1;
            if(errors<=5) $display("Mismatch at %0t",$time);
        end
    end
endtask

task step; begin #2; check; end endtask

initial begin
    
    
    for(i=0;i<4096;i=i+1) begin {ALUOp,Funct7,Funct3}=i; step; end
    $finish;
end
final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule

