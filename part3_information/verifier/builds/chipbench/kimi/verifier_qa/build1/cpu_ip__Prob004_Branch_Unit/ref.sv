module RefModule(input[8:0]Cur_PC,input[31:0]Imm,input JalrSel,Branch,input[31:0]AluResult,output[31:0]PC_Imm,PC_Four,BrPC,output PcSel);
wire bs=Branch&&AluResult[0];assign PC_Imm={23'b0,Cur_PC}+Imm;assign PC_Four={23'b0,Cur_PC}+4;
assign BrPC=JalrSel?AluResult:bs?PC_Imm:0;assign PcSel=JalrSel|bs;
endmodule
