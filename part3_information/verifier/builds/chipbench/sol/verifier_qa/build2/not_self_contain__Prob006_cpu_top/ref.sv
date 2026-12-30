module RefModule(output wire readM, output wire [15:0] address, inout wire [15:0] data, input inputReady,reset_n,clk, output reg [15:0] num_inst, output wire [15:0] output_port);
reg [15:0] pc,inst,regs[0:3];
reg executing;
wire [3:0] op=inst[15:12];
wire [1:0] rs=inst[11:10],rt=inst[9:8],rd=inst[7:6];
wire [5:0] func=inst[5:0];
wire signed [15:0] imm={{8{inst[7]}},inst[7:0]};
wire [15:0] av=regs[rs],bv=regs[rt];
reg [15:0] nextpc;
wire ref_RegDst,ref_Jump,ref_Branch,ref_MemRead,ref_MemtoReg,ref_MemWrite,ref_ALUSrc,ref_RegWrite,ref_OpenPort;
wire [3:0] ref_ALUOp;
Control ref_control(.opcode(op),.func(func),.RegDst(ref_RegDst),.Jump(ref_Jump),.Branch(ref_Branch),.MemRead(ref_MemRead),.MemtoReg(ref_MemtoReg),.ALUOp(ref_ALUOp),.MemWrite(ref_MemWrite),.ALUSrc(ref_ALUSrc),.RegWrite(ref_RegWrite),.OpenPort(ref_OpenPort));
wire [15:0] ref_rf1,ref_rf2,ref_alu_result; wire ref_bcond;
RF ref_rf(.write(1'b0),.clk(clk),.reset_n(reset_n),.addr1(2'd0),.addr2(2'd0),.addr3(2'd0),.data1(ref_rf1),.data2(ref_rf2),.data3(16'd0));
ALU ref_alu(.A(16'sd0),.B(16'sd0),.OP(4'd0),.C(ref_alu_result),.bcond(ref_bcond));
integer j;
assign readM=reset_n && !executing;
assign address=pc;
assign data=16'bz;
assign output_port=reset_n && executing && op==15 && func==28 ? av : 16'bz;
always @(posedge clk or negedge reset_n) if(!reset_n) begin
pc<=0; inst<=0; executing<=0; num_inst<=0;
for(j=0;j<4;j=j+1) regs[j]<=0;
end else if(!executing) begin
if(inputReady) begin inst<=data; executing<=1; end
end else begin
nextpc=pc+1'b1;
case(op)
4:regs[rt]<=av+imm;
5:regs[rt]<=av|imm;
6:regs[rt]<={inst[7:0],8'b0};
1:if(av==bv) nextpc=pc+imm;
9:nextpc={pc[15:12],inst[11:0]};
15:case(func)
0:regs[rd]<=av+bv;
1:regs[rd]<=av-bv;
3:regs[rd]<=av|bv;
endcase
endcase
pc<=nextpc; num_inst<=num_inst+1'b1; executing<=0;
end
endmodule
