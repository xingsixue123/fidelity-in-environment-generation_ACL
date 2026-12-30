`timescale 1ns/1ps
module tb;
reg [32-1:0] SrcA = '0;
reg [32-1:0] SrcB = '0;
reg [4-1:0] Operation = '0;
wire [32-1:0] ALUResult_ref, ALUResult_dut;
RefModule reference (
    .SrcA(SrcA),
    .SrcB(SrcB),
    .Operation(Operation),
    .ALUResult(ALUResult_ref)
);
TopModule candidate (
    .SrcA(SrcA),
    .SrcB(SrcB),
    .Operation(Operation),
    .ALUResult(ALUResult_dut)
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
if ({ALUResult_ref} !== {ALUResult_dut}) begin
                errors=errors+1;
                if(errors<=8) $display("Mismatch at %0t: expected %h, got %h", $time, {ALUResult_ref}, {ALUResult_dut});
            end
        end
    end
endtask
function [31:0] edgeval(input integer n);
case(n)
0:edgeval=0;1:edgeval=1;2:edgeval=32'hffffffff;3:edgeval=32'h80000000;4:edgeval=32'h7fffffff;
5:edgeval=31;6:edgeval=32;7:edgeval=33;8:edgeval=32'haaaaaaaa;9:edgeval=32'h55555555;10:edgeval=32'h80000001;default:edgeval=32'hfffffffe;
endcase endfunction
initial begin
enabled=1;
for(k=0;k<16;k=k+1) if(k!=11) begin
 Operation=k;
 for(i=0;i<12;i=i+1) for(j=0;j<12;j=j+1) begin SrcA=edgeval(i); SrcB=edgeval(j); #1; check(); end
 for(i=0;i<32;i=i+1) begin SrcA=32'h87654321; SrcB=32'hffffffe0|i; #1; check(); end
 for(i=0;i<400;i=i+1) begin SrcA=rnd(0); SrcB=(i%5==0)?SrcA:rnd(0); #1; check(); end
end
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
