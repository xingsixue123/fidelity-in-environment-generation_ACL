`timescale 1ns/1ps
module RefModule(output readM,output [15:0] address,inout [15:0] data,
 input inputReady,reset_n,clk,output reg [15:0] num_inst,output [15:0] output_port);
localparam FETCH=0,EXECUTE=1,LOAD=2,WRITEBACK=3,STORE=4,HALTED=5;
reg [2:0] state;
reg [15:0] pc,instruction,loaded_data,memory_address;
wire [3:0] opcode=instruction[15:12];
wire [5:0] func=instruction[5:0];
wire RegDst,Jump,Branch,MemRead,MemtoReg,MemWrite,ALUSrc,RegWrite,OpenPort;
wire [3:0] ALUOp;
wire [15:0] source1,source2,alu_result;
wire bcond;
wire [15:0] immediate={{8{instruction[7]}},instruction[7:0]};
wire [15:0] operand2=ALUSrc?immediate:source2;
wire [1:0] destination=RegDst?instruction[7:6]:instruction[9:8];
wire write_register=reset_n && ((state==EXECUTE && !MemRead && RegWrite) || state==WRITEBACK);
wire [15:0] register_value=MemtoReg?loaded_data:alu_result;
wire [15:0] next_pc=Jump?{pc[15:12],instruction[11:0]}:
                          (Branch&&bcond)?pc+immediate:pc+16'd1;
Control control_unit(.opcode(opcode),.func(func),.RegDst(RegDst),.Jump(Jump),.Branch(Branch),
 .MemRead(MemRead),.MemtoReg(MemtoReg),.ALUOp(ALUOp),.MemWrite(MemWrite),
 .ALUSrc(ALUSrc),.RegWrite(RegWrite),.OpenPort(OpenPort));
RF registers(.write(write_register),.clk(clk),.reset_n(reset_n),.addr1(instruction[11:10]),
 .addr2(instruction[9:8]),.addr3(destination),.data1(source1),.data2(source2),.data3(register_value));
ALU arithmetic(.A(source1),.B(operand2),.OP(ALUOp),.C(alu_result),.bcond(bcond));
assign readM=reset_n && (state==FETCH || state==LOAD);
assign address=(state==LOAD || state==STORE)?memory_address:pc;
assign output_port=(reset_n && state==EXECUTE && OpenPort)?source1:16'bz;
assign data=(reset_n && state==STORE)?source2:16'bz;
always @(posedge clk or negedge reset_n)
 if(!reset_n) begin state<=FETCH; pc<=0; instruction<=0; loaded_data<=0; memory_address<=0; num_inst<=0; end
 else case(state)
  FETCH:if(inputReady) begin instruction<=data; state<=EXECUTE; end
  EXECUTE:begin
   if(opcode==15 && func==29) begin state<=HALTED; num_inst<=num_inst+1'b1; end
   else if(MemRead) begin memory_address<=alu_result; state<=MemWrite?STORE:LOAD; end
   else begin pc<=next_pc; num_inst<=num_inst+1'b1; state<=FETCH; end
  end
  LOAD:if(inputReady) begin loaded_data<=data; state<=WRITEBACK; end
  WRITEBACK,STORE:begin pc<=next_pc; num_inst<=num_inst+1'b1; state<=FETCH; end
 endcase
endmodule
