`timescale 1ns/1ps
module tb;
    reg clk=0; always #5 clk=~clk;
    reg [8:0] Cur_PC; reg [31:0] Imm, AluResult; reg JalrSel, Branch;
    wire [31:0] p1,f1,b1,p2,f2,b2; wire s1,s2;
    integer errors=0,samples=0,i;
    RefModule r(.Cur_PC(Cur_PC),.Imm(Imm),.JalrSel(JalrSel),.Branch(Branch),.AluResult(AluResult),
        .PC_Imm(p1),.PC_Four(f1),.BrPC(b1),.PcSel(s1));
    TopModule d(.Cur_PC(Cur_PC),.Imm(Imm),.JalrSel(JalrSel),.Branch(Branch),.AluResult(AluResult),
        .PC_Imm(p2),.PC_Four(f2),.BrPC(b2),.PcSel(s2));
    always @(posedge clk) begin #1; samples=samples+1;
        if ({p1,f1,b1,s1} !== {p2,f2,b2,s2}) begin errors=errors+1; if(errors<5) $display("bad PC=%h Imm=%h j=%b br=%b alu=%h",Cur_PC,Imm,JalrSel,Branch,AluResult); end
    end
    initial begin
        Cur_PC=0; Imm=0; AluResult=0; JalrSel=0; Branch=0;
        for(i=0;i<200;i=i+1) begin @(negedge clk);
            Cur_PC=$urandom; Imm=$urandom; AluResult=$urandom; JalrSel=$urandom; Branch=$urandom;
            if (i%7==0) Imm=32'hffff_fffc;
            if (i%11==0) Cur_PC=9'h1ff;
        end
        repeat(3) @(negedge clk); $finish;
    end
    initial begin #20000; $display("TIMEOUT"); $finish; end
    final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
