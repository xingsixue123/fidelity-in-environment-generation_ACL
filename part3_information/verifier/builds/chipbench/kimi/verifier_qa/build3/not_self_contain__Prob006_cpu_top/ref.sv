module RefModule(output readM,output[15:0]address,inout[15:0]data,input inputReady,reset_n,clk,
    output reg[15:0]num_inst,output[15:0]output_port);
    localparam FETCH=0,EXECUTE=1;
    reg state;
    reg[15:0]pc,instruction;
    wire[3:0]opcode=instruction[15:12];
    wire[5:0]func=instruction[5:0];
    wire RegDst,Jump,Branch,MemRead,MemtoReg,MemWrite,ALUSrc,RegWrite,OpenPort;
    wire[3:0]ALUOp;
    wire[15:0]rf_data1,rf_data2;
    wire[15:0]immediate={{8{instruction[7]}},instruction[7:0]};
    wire[15:0]alu_b=ALUSrc?immediate:rf_data2;
    wire[15:0]alu_result;
    wire branch_condition;
    wire rf_write=(state==EXECUTE)&&RegWrite;
    wire[1:0]rf_write_address=RegDst?instruction[7:6]:instruction[9:8];
    wire[15:0]next_pc=Jump?{pc[15:12],instruction[11:0]}:
        (Branch&&branch_condition)?pc+immediate:pc+1'b1;
    Control control_i(.opcode(opcode),.func(func),.RegDst(RegDst),.Jump(Jump),.Branch(Branch),
        .MemRead(MemRead),.MemtoReg(MemtoReg),.ALUOp(ALUOp),.MemWrite(MemWrite),.ALUSrc(ALUSrc),
        .RegWrite(RegWrite),.OpenPort(OpenPort));
    RF rf_i(.write(rf_write),.clk(clk),.reset_n(reset_n),.addr1(instruction[11:10]),.addr2(instruction[9:8]),
        .addr3(rf_write_address),.data1(rf_data1),.data2(rf_data2),.data3(alu_result));
    ALU alu_i(.A(rf_data1),.B(alu_b),.OP(ALUOp),.C(alu_result),.bcond(branch_condition));
    assign readM=reset_n&&(state==FETCH);
    assign address=pc;
    assign data=16'bz;
    assign output_port=(reset_n&&state==EXECUTE&&OpenPort)?rf_data1:16'bz;
    always @(posedge clk or negedge reset_n)begin
        if(!reset_n)begin state<=FETCH;pc<=0;instruction<=0;num_inst<=0;end
        else if(state==FETCH)begin
            if(inputReady)begin instruction<=data;state<=EXECUTE;end
        end else begin pc<=next_pc;num_inst<=num_inst+1;state<=FETCH;end
    end
endmodule
