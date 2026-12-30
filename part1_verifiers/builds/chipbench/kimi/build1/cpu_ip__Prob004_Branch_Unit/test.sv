module tb;
    logic [8:0] Cur_PC; logic [31:0] Imm,AluResult; logic JalrSel,Branch;
    wire [31:0] rp0,rp1,rp2,dp0,dp1,dp2; wire rs,ds;
    integer errors=0,samples=0,i;
    RefModule r(.Cur_PC,.Imm,.JalrSel,.Branch,.AluResult,.PC_Imm(rp0),.PC_Four(rp1),.BrPC(rp2),.PcSel(rs));
    TopModule d(.Cur_PC,.Imm,.JalrSel,.Branch,.AluResult,.PC_Imm(dp0),.PC_Four(dp1),.BrPC(dp2),.PcSel(ds));
    initial begin
        for(i=0;i<2000;i=i+1) begin
            Cur_PC=$urandom; Imm=$urandom; AluResult=$urandom; Branch=$urandom; JalrSel=$urandom;
            if(i<8) begin JalrSel=i[0]; Branch=i[1]; AluResult={31'b0,i[2]}; end
            #1;samples=samples+1;if({rp0,rp1,rp2,rs}!=={dp0,dp1,dp2,ds})errors=errors+1;
        end
    end
    final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
