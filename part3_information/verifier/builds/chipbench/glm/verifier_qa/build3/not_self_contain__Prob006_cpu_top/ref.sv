`define FUNC_ADD 6'd0
`define FUNC_SUB 6'd1
`define FUNC_AND 6'd2
`define FUNC_ORR 6'd3
`define FUNC_NOT 6'd4
`define FUNC_TCP 6'd5
`define FUNC_SHL 6'd6
`define FUNC_SHR 6'd7
`define FUNC_RWD 6'd27
`define FUNC_WWD 6'd28
`define FUNC_JPR 6'd25
`define FUNC_JRL 6'd26
`define FUNC_HLT 6'd29
`define FUNC_ENI 6'd30
`define FUNC_DSI 6'd31
`define OPCODE_ADI 4'd4
`define OPCODE_ORI 4'd5
`define OPCODE_LHI 4'd6
`define OPCODE_LWD 4'd7
`define OPCODE_SWD 4'd8
`define OPCODE_BNE 4'd0
`define OPCODE_BEQ 4'd1
`define OPCODE_BGZ 4'd2
`define OPCODE_BLZ 4'd3
`define OPCODE_JMP 4'd9
`define OPCODE_JAL 4'd10
`define OPCODE_R   4'd15

module Control(input [3:0] opcode,input [5:0] func,output RegDst,Jump,Branch,
    MemRead,MemtoReg,output reg [3:0] ALUOp,output MemWrite,ALUSrc,RegWrite,OpenPort);
assign RegDst=(opcode==`OPCODE_R); assign Jump=(opcode==`OPCODE_JMP||opcode==`OPCODE_JAL);
assign Branch=(opcode==`OPCODE_BEQ||opcode==`OPCODE_BNE||opcode==`OPCODE_BGZ||opcode==`OPCODE_BLZ);
assign MemRead=(opcode==`OPCODE_LWD||opcode==`OPCODE_SWD); assign MemtoReg=(opcode==`OPCODE_LWD);
assign MemWrite=(opcode==`OPCODE_SWD); assign ALUSrc=!(opcode==`OPCODE_R||opcode==`OPCODE_BEQ||opcode==`OPCODE_BNE);
assign RegWrite=!(opcode==`OPCODE_SWD||opcode==`OPCODE_BEQ||opcode==`OPCODE_BNE||opcode==`OPCODE_BGZ||opcode==`OPCODE_BLZ||opcode==`OPCODE_JMP||func==`FUNC_WWD);
assign OpenPort=(opcode==`OPCODE_R & func==`FUNC_WWD);
always @(*) begin
 if(opcode==`OPCODE_R & func<8) ALUOp=func[3:0];
 else if(opcode==`OPCODE_ADI||opcode==`OPCODE_LWD||opcode==`OPCODE_SWD) ALUOp=0;
 else if(opcode==`OPCODE_ORI) ALUOp=3; else if(opcode==`OPCODE_LHI) ALUOp=8;
 else if(opcode==`OPCODE_BNE) ALUOp=9; else if(opcode==`OPCODE_BEQ) ALUOp=10;
 else if(opcode==`OPCODE_BGZ) ALUOp=11; else if(opcode==`OPCODE_BLZ) ALUOp=12; else ALUOp=15;
end
endmodule

module RF(input write,input clk,input reset_n,input [1:0] addr1,addr2,addr3,
    output [15:0] data1,data2,input [15:0] data3);
reg [63:0] register;
always @(posedge clk,negedge reset_n) begin
 if(!reset_n) register<=64'b0; else if(write) register[16*addr3+:16]<=data3;
end
assign data1=register[16*addr1+:16]; assign data2=register[16*addr2+:16];
endmodule

module ALU(input signed [15:0] A,B,input [3:0] OP,output reg [15:0] C,output bcond);
always @(*) case(OP)
 0:C=A+B;1:C=A-B;2:C=A&B;3:C=A|B;4:C=~A;5:C=~A+1'b1;6:C=A<<1;7:C=A>>>1;
 8:C={B[7:0],8'b0};9:C=A-B;10:C=A-B;11:C=A;12:C=A;default:C=16'bz;
endcase
assign bcond=OP==9?(C!=0):OP==10?(C==0):OP==11?(C>0):OP==12?(C<0):0;
endmodule

module RefModule(output readM,output logic [15:0] address,inout wire [15:0] data,
    input inputReady,reset_n,clk,output logic [15:0] num_inst,output logic [15:0] output_port);
    typedef enum logic {FETCH,EXEC} state_t;
    state_t state;
    logic [15:0] pc,instruction;
    logic RegDst,Jump,Branch,MemRead,MemtoReg,MemWrite,ALUSrc,RegWrite,OpenPort;
    logic [3:0] ALUOp;
    logic [15:0] rf_data1,rf_data2,alu_result,next_pc,write_data;
    logic [1:0] rs,rt,rd;
    logic [5:0] func;
    logic [15:0] imm;
    logic bcond,rf_write;

    assign rs=instruction[11:10]; assign rt=instruction[9:8]; assign rd=instruction[7:6];
    assign func=instruction[5:0]; assign imm={{8{instruction[7]}},instruction[7:0]};
    Control ctrl(.opcode(instruction[15:12]),.func,.RegDst,.Jump,.Branch,.MemRead,.MemtoReg,.ALUOp,.MemWrite,.ALUSrc,.RegWrite,.OpenPort);
    RF rf(.write(rf_write),.clk,.reset_n,.addr1(rs),.addr2(rt),.addr3(RegDst?rd:rt),.data1(rf_data1),.data2(rf_data2),.data3(write_data));
    logic signed [15:0] alu_a, alu_b;
    assign alu_a=$signed(rf_data1);
    assign alu_b=$signed(ALUSrc?imm:rf_data2);
    ALU alu(.A(alu_a),.B(alu_b),.OP(ALUOp),.C(alu_result),.bcond);
    assign readM=(reset_n && state==FETCH);
    assign address=pc;
    assign rf_write=(state==EXEC && RegWrite);
    assign next_pc=Jump ? {pc[15:12],instruction[11:0]} :
                          ((Branch && bcond) ? pc+imm : pc+1);
    always_comb begin
        if (state==EXEC && OpenPort) output_port=rf_data1;
        else output_port=16'bz;
    end
    always_ff @(posedge clk or negedge reset_n) begin
        if (!reset_n) begin
            state<=FETCH; pc<=0; num_inst<=0; instruction<=0; write_data<=0;
        end else begin
            case (state)
                FETCH: if (inputReady) begin instruction<=data; state<=EXEC; end
                EXEC: begin
                    if (RegWrite) write_data<=alu_result;
                    pc<=next_pc;
                    num_inst<=num_inst+1;
                    state<=FETCH;
                end
            endcase
        end
    end
endmodule
