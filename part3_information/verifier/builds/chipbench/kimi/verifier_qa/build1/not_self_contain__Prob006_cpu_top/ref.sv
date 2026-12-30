module RefModule(output readM,output[15:0]address,inout[15:0]data,input inputReady,reset_n,clk,output reg[15:0]num_inst,output[15:0]output_port);
reg[15:0]pc,ir;reg executing;wire[3:0]opcode;wire[5:0]func;wire RegDst,Jump,Branch,MemRead,MemtoReg,MemWrite,ALUSrc,RegWrite,OpenPort;wire[3:0]ALUOp;wire[15:0]rd1,rd2,alu_b;wire[15:0]alu_c;wire bcond;wire[15:0]wb;wire[1:0]wa;
assign opcode=ir[15:12];assign func=ir[5:0];assign alu_b=ALUSrc?{{8{ir[7]}},ir[7:0]}:rd2;assign wb=MemtoReg?data:alu_c;assign wa=RegDst?ir[7:6]:ir[9:8];
Control ctrl(opcode,func,RegDst,Jump,Branch,MemRead,MemtoReg,ALUOp,MemWrite,ALUSrc,RegWrite,OpenPort);
RF rf(executing&&RegWrite,clk,reset_n,ir[11:10],ir[9:8],wa,rd1,rd2,wb);
ALU alu(rd1,alu_b,ALUOp,alu_c,bcond);
assign readM=reset_n&&!executing;assign address=pc;assign data=16'bz;assign output_port=(reset_n&&executing&&OpenPort)?rd1:16'bz;
always@(posedge clk or negedge reset_n)if(!reset_n)begin pc<=0;ir<=0;executing<=0;num_inst<=0;end else if(!executing)begin if(inputReady)begin ir<=data;executing<=1;end end else begin executing<=0;num_inst<=num_inst+1;if(Jump)pc<={pc[15:12],ir[11:0]};else if(Branch&&bcond)pc<=pc+{{8{ir[7]}},ir[7:0]};else pc<=pc+1;end endmodule
