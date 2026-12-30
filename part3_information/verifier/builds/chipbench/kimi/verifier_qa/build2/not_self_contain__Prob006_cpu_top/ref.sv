module RefModule(output readM,output[15:0]address,inout[15:0]data,input inputReady,reset_n,clk,output reg[15:0]num_inst,output[15:0]output_port);
localparam FETCH=0,EXECUTE=1;reg state;reg[15:0]pc,instruction;
wire[3:0]opcode=instruction[15:12];wire[5:0]func=instruction[5:0];wire[1:0]rs=instruction[11:10],rt=instruction[9:8],rd=instruction[7:6];
wire RegDst,Jump,Branch,MemRead,MemtoReg,MemWrite,ALUSrc,RegWrite,OpenPort,bcond;wire[3:0]ALUOp;
Control ctrl(opcode,func,RegDst,Jump,Branch,MemRead,MemtoReg,ALUOp,MemWrite,ALUSrc,RegWrite,OpenPort);
wire[15:0]read_data1,read_data2;
wire[15:0]imm_ext;
assign imm_ext={{8{instruction[7]}},instruction[7:0]};
wire[15:0]alu_b;
wire[15:0]alu_result;
assign alu_b=ALUSrc?imm_ext:read_data2;
RF rf(RegWrite&&state==EXECUTE,clk,reset_n,rs,rt,RegDst?rd:rt,read_data1,read_data2,MemtoReg?data:alu_result);
ALU alu(read_data1,alu_b,ALUOp,alu_result,bcond);
assign readM=reset_n&&(state==FETCH);assign address=pc;assign output_port=(reset_n&&state==EXECUTE&&OpenPort)?read_data1:16'bz;
wire[15:0]next_pc=Jump?{pc[15:12],instruction[11:0]}:(Branch&&bcond)?pc+imm_ext:pc+1;
always @(posedge clk or negedge reset_n)begin
 if(!reset_n)begin state<=FETCH;pc<=0;instruction<=0;num_inst<=0;end
 else case(state)
 FETCH:if(inputReady)begin instruction<=data;state<=EXECUTE;end
 EXECUTE:begin pc<=next_pc;num_inst<=num_inst+1;state<=FETCH;end
 endcase
end endmodule
