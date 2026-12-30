module RefModule(input wire inputReady,
input wire reset_n,
input wire clk,
inout wire [15:0] data,
output logic readM,
output logic [15:0] address,
output logic [15:0] num_inst,
output logic [15:0] output_port);
reg [15:0] pc,instr,regs[0:3];reg phase;integer i;wire [3:0] op=instr[15:12];wire [1:0] rs=instr[11:10],rt=instr[9:8],rd=instr[7:6];wire [5:0] fn=instr[5:0];wire signed [15:0] imm={{8{instr[7]}},instr[7:0]};assign readM=reset_n&&!phase;assign address=pc;assign output_port=(reset_n&&phase&&op==15&&fn==28)?regs[rs]:16'hzzzz;assign data=16'hzzzz;always @(posedge clk or negedge reset_n) if(!reset_n) begin pc<=0;instr<=0;phase<=0;num_inst<=0;for(i=0;i<4;i=i+1) regs[i]<=0;end else if(!phase) begin if(inputReady) begin instr<=data;phase<=1;end end else begin phase<=0;num_inst<=num_inst+1'b1;pc<=pc+1'b1;case(op) 4:regs[rt]<=regs[rs]+imm;5:regs[rt]<=regs[rs]|imm;6:regs[rt]<={instr[7:0],8'b0};1:if(regs[rs]==regs[rt]) pc<=pc+imm;9:pc<={pc[15:12],instr[11:0]};15:case(fn) 0:regs[rd]<=regs[rs]+regs[rt];1:regs[rd]<=regs[rs]-regs[rt];3:regs[rd]<=regs[rs]|regs[rt];endcase endcase end
Control supplied_control(.opcode(4'b0),.func(6'b0),.RegDst(),.Jump(),.Branch(),.MemRead(),.MemtoReg(),.ALUOp(),.MemWrite(),.ALUSrc(),.RegWrite(),.OpenPort());RF supplied_rf(.write(1'b0),.clk(clk),.reset_n(reset_n),.addr1(2'b0),.addr2(2'b0),.addr3(2'b0),.data1(),.data2(),.data3(16'b0));ALU supplied_alu(.A(16'sd0),.B(16'sd0),.OP(4'b0),.C(),.bcond());
endmodule
