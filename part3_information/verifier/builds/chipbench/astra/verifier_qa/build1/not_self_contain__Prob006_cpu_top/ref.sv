// Reference behavior derived from prompt.txt and the owner clarifications.
module RefModule(
    inout wire [15:0] data,
    input wire clk,
    input wire reset_n,
    input wire inputReady,
    output logic readM,
    output logic [15:0] address,
    output logic [15:0] num_inst,
    output logic [15:0] output_port);
reg [15:0] pc,instruction,memory_address,memory_data;
integer phase;
wire regdst,jump,branch,memread,memtoreg,memwrite,alusrc,regwrite,openport;
wire [3:0] operation;
wire [15:0] rs_value,rt_value,alu_value;
wire condition;
wire [15:0] immediate={{8{instruction[7]}},instruction[7:0]};
wire [1:0] destination=regdst ? instruction[7:6]:instruction[9:8];
wire write_rf=reset_n && ((phase==1 && regwrite && !memread) || phase==3);
wire [15:0] write_value=phase==3 ? memory_data:alu_value;
wire [15:0] next_pc=jump ? {pc[15:12],instruction[11:0]} :
    (branch && condition) ? pc+immediate : pc+16'd1;
Control control(.opcode(instruction[15:12]),.func(instruction[5:0]),.RegDst(regdst),
 .Jump(jump),.Branch(branch),.MemRead(memread),.MemtoReg(memtoreg),.ALUOp(operation),
 .MemWrite(memwrite),.ALUSrc(alusrc),.RegWrite(regwrite),.OpenPort(openport));
RF registers(.write(write_rf),.clk(clk),.reset_n(reset_n),.addr1(instruction[11:10]),
 .addr2(instruction[9:8]),.addr3(destination),.data1(rs_value),.data2(rt_value),.data3(write_value));
ALU arithmetic(.A(rs_value),.B(alusrc ? immediate:rt_value),.OP(operation),.C(alu_value),.bcond(condition));
assign readM=reset_n && (phase==0 || (phase==2 && !memwrite));
assign address=phase==2 || phase==3 ? memory_address:pc;
assign output_port=(reset_n && phase==1 && openport) ? rs_value:16'bz;
assign data=(reset_n && phase==2 && memwrite) ? rt_value:16'bz;
always @(posedge clk or negedge reset_n)
 if(!reset_n) begin pc<=0; instruction<=0; memory_address<=0; memory_data<=0; num_inst<=0; phase<=0; end
 else case(phase)
  0:if(inputReady) begin instruction<=data; phase<=1; end
  1:begin
    if(memread) begin memory_address<=alu_value; phase<=2; end
    else begin
      num_inst<=num_inst+1;
      if(instruction[15:12]==15 && instruction[5:0]==29) phase<=4;
      else begin pc<=next_pc; phase<=0; end
    end
  end
  2:if(memwrite) begin pc<=next_pc; num_inst<=num_inst+1; phase<=0; end
    else if(inputReady) begin memory_data<=data; phase<=3; end
  3:begin pc<=next_pc; num_inst<=num_inst+1; phase<=0; end
 endcase
endmodule
