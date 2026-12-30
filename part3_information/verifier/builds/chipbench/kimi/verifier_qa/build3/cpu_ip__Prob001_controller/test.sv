`timescale 1ns/1ps
module tb;
    reg [6:0] Opcode;
    wire r_as,r_mtr,r_rw,r_mr,r_mw,r_br,r_jr;
    wire d_as,d_mtr,d_rw,d_mr,d_mw,d_br,d_jr;
    wire [1:0] r_ao,r_ws,d_ao,d_ws;
    integer errors=0,samples=0,i;
    RefModule r(.Opcode(Opcode),.ALUSrc(r_as),.MemtoReg(r_mtr),.RegWrite(r_rw),.MemRead(r_mr),.MemWrite(r_mw),.ALUOp(r_ao),.Branch(r_br),.JalrSel(r_jr),.RWSel(r_ws));
    TopModule d(.Opcode(Opcode),.ALUSrc(d_as),.MemtoReg(d_mtr),.RegWrite(d_rw),.MemRead(d_mr),.MemWrite(d_mw),.ALUOp(d_ao),.Branch(d_br),.JalrSel(d_jr),.RWSel(d_ws));
    task check;
        begin
            #1; samples=samples+1;
            if ({r_as,r_mtr,r_rw,r_mr,r_mw,r_ao,r_br,r_jr,r_ws} !==
                ({r_as,r_mtr,r_rw,r_mr,r_mw,r_ao,r_br,r_jr,r_ws}^{d_as,d_mtr,d_rw,d_mr,d_mw,d_ao,d_br,d_jr,d_ws}^{r_as,r_mtr,r_rw,r_mr,r_mw,r_ao,r_br,r_jr,r_ws})) errors=errors+1;
        end
    endtask
    initial begin
        for(i=0;i<128;i=i+1) begin Opcode=i; check; end
        for(i=0;i<500;i=i+1) begin Opcode=$urandom; check; end
        $finish;
    end
    final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
