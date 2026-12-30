`timescale 1ns/1ps
module tb;
reg [2-1:0] ALUOp = '0;
reg [7-1:0] Funct7 = '0;
reg [3-1:0] Funct3 = '0;
wire [4-1:0] Operation_ref, Operation_dut;
RefModule reference (
    .ALUOp(ALUOp),
    .Funct7(Funct7),
    .Funct3(Funct3),
    .Operation(Operation_ref)
);
TopModule candidate (
    .ALUOp(ALUOp),
    .Funct7(Funct7),
    .Funct3(Funct3),
    .Operation(Operation_dut)
);
integer errors=0, samples=0;
reg enabled=0, done=0;
integer i,j,k;
reg [31:0] rng=32'hc0ffee31;
function [31:0] rnd;
    input dummy;
    begin
        rng=rng^(rng<<13); rng=rng^(rng>>17); rng=rng^(rng<<5);
        rnd=rng;
    end
endfunction
// Compare after delta-cycle and nonblocking updates have settled.
task check;
    begin
        if(enabled) begin
            samples=samples+1;
if ({Operation_ref} !== {Operation_dut}) begin
                errors=errors+1;
                if(errors<=8) $display("Mismatch at %0t: expected %h, got %h", $time, {Operation_ref}, {Operation_dut});
            end
        end
    end
endtask

initial begin
enabled=1; for(i=0;i<4096;i=i+1) begin {ALUOp,Funct7,Funct3}=i; #1; check(); end
done=1; $finish;
end
initial begin
    #100000000; $display("TIMEOUT"); $finish;
end
final begin
    if(!done) errors=errors+1;
    $display("Mismatches: %0d in %0d samples", errors, samples);
end
endmodule
