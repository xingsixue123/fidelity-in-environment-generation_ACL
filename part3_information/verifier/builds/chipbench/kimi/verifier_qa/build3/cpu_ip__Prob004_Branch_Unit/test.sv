`timescale 1ns/1ps
module tb;
    reg [8:0] Cur_PC;
    reg [31:0] Imm, AluResult;
    reg JalrSel, Branch;
    wire [31:0] rpi,rf4,rbr,dpi,df4,dbr;
    wire rsel,dsel;
    integer errors=0,samples=0,i;
    RefModule r(.Cur_PC(Cur_PC),.Imm(Imm),.JalrSel(JalrSel),.Branch(Branch),.AluResult(AluResult),.PC_Imm(rpi),.PC_Four(rf4),.BrPC(rbr),.PcSel(rsel));
    TopModule d(.Cur_PC(Cur_PC),.Imm(Imm),.JalrSel(JalrSel),.Branch(Branch),.AluResult(AluResult),.PC_Imm(dpi),.PC_Four(df4),.BrPC(dbr),.PcSel(dsel));
    initial begin
        for(i=0;i<1000;i=i+1) begin
            Cur_PC=$urandom; Imm=$urandom; AluResult=$urandom;
            JalrSel=$urandom; Branch=$urandom;
            if(i<4) begin Branch=i[1]; JalrSel=i[0]; AluResult=32'h12345678|i[0]; end
            #1; samples=samples+1;
            if ({rpi,rf4,rbr,rsel} !== ({rpi,rf4,rbr,rsel}^{dpi,df4,dbr,dsel}^{rpi,rf4,rbr,rsel})) errors=errors+1;
        end
        $finish;
    end
    final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
