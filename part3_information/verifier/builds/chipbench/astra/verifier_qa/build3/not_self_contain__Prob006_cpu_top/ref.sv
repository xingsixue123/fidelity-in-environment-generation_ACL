module RefModule (
    input wire inputReady,
    input wire reset_n,
    input wire clk,
    inout wire [15:0] data,
    output logic readM,
    output logic [15:0] address,
    output logic [15:0] num_inst,
    output logic [15:0] output_port
);
localparam FETCH=0,EXECUTE=1,LOAD=2,WRITEBACK=3,STORE=4,HALTED=5;
integer state;
reg [15:0] pc,instruction,data_reg,memory_address;
wire RegDst,Jump,Branch,MemRead,MemtoReg,MemWrite,ALUSrc,RegWrite,OpenPort;
wire [3:0] alu_op;
wire [15:0] source1,source2,alu_result;
wire bcond;
wire [15:0] immediate={{8{instruction[7]}},instruction[7:0]};
wire [15:0] next_pc=Jump?{pc[15:12],instruction[11:0]}:
                      (Branch && bcond ? pc+immediate : pc+16'd1);
wire register_write=reset_n && ((state==EXECUTE && !MemRead && RegWrite) || state==WRITEBACK);
Control control(.opcode(instruction[15:12]),.func(instruction[5:0]),
 .RegDst(RegDst),.Jump(Jump),.Branch(Branch),.MemRead(MemRead),.MemtoReg(MemtoReg),
 .ALUOp(alu_op),.MemWrite(MemWrite),.ALUSrc(ALUSrc),.RegWrite(RegWrite),.OpenPort(OpenPort));
RF registers(.write(register_write),.clk(clk),.reset_n(reset_n),
 .addr1(instruction[11:10]),.addr2(instruction[9:8]),.addr3(RegDst?instruction[7:6]:instruction[9:8]),
 .data1(source1),.data2(source2),.data3(state==WRITEBACK?data_reg:alu_result));
ALU arithmetic(.A(source1),.B(ALUSrc?immediate:source2),.OP(alu_op),.C(alu_result),.bcond(bcond));
assign readM=reset_n && (state==FETCH || state==LOAD);
assign address=(state==LOAD || state==STORE || state==WRITEBACK)?memory_address:pc;
assign data=reset_n && state==STORE?source2:16'bz;
assign output_port=reset_n && state==EXECUTE && OpenPort?source1:16'bz;
always @(posedge clk or negedge reset_n)
 if(!reset_n) begin state<=FETCH;pc<=0;instruction<=0;num_inst<=0;data_reg<=0;memory_address<=0;end
 else case(state)
  FETCH:if(inputReady) begin instruction<=data;state<=EXECUTE;end
  EXECUTE:begin
   if(MemRead) begin memory_address<=alu_result;state<=MemWrite?STORE:LOAD;end
   else begin
    num_inst<=num_inst+1'b1;
    if(instruction[15:12]==15 && instruction[5:0]==29) state<=HALTED;
    else begin pc<=next_pc;state<=FETCH;end
   end
  end
  LOAD:if(inputReady) begin data_reg<=data;state<=WRITEBACK;end
  WRITEBACK,STORE:begin pc<=next_pc;num_inst<=num_inst+1'b1;state<=FETCH;end
 endcase
endmodule
