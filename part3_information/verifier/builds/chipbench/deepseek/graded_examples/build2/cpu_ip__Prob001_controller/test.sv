`timescale 1ps/1ps
module stimulus_gen (
    input clk,
    output logic [6:0] Opcode
);
    integer i;
    initial begin
        Opcode = 0;
        @(posedge clk);
        for (i = 0; i < 128; i = i + 1) begin @(posedge clk); Opcode <= i[6:0]; end
        repeat (300) @(posedge clk) Opcode <= $urandom;
        #1 $finish;
    end
endmodule

module tb;
    reg clk = 0;
    always #5 clk = ~clk;
    logic [6:0] Opcode;
    logic ar, mr, rw, mrd, mwr, br, jr;
    logic [1:0] ao, rws;
    logic ard, mrdd, rwd, mrdd2, mwrd, brd, jrd;
    logic [1:0] aod, rwsd;
    integer errors = 0, samples = 0;
    stimulus_gen stim(.clk(clk), .Opcode(Opcode));
    RefModule r(.Opcode(Opcode), .ALUSrc(ar), .MemtoReg(mr), .RegWrite(rw), .MemRead(mrd),
                .MemWrite(mwr), .ALUOp(ao), .Branch(br), .JalrSel(jr), .RWSel(rws));
    TopModule d(.Opcode(Opcode), .ALUSrc(ard), .MemtoReg(mrdd), .RegWrite(rwd), .MemRead(mrdd2),
                .MemWrite(mwrd), .ALUOp(aod), .Branch(brd), .JalrSel(jrd), .RWSel(rwsd));
    always @(posedge clk or negedge clk) begin
        #1;
        samples = samples + 1;
        if ({ar,mr,rw,mrd,mwr,ao,br,jr,rws} !== {ard,mrdd,rwd,mrdd2,mwrd,aod,brd,jrd,rwsd}) errors = errors + 1;
    end
    final $display("Mismatches: %0d in %0d samples", errors, samples);
    initial begin #2000000; $display("TIMEOUT"); $finish; end
endmodule
