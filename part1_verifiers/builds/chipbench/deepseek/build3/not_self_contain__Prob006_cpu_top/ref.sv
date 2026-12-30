module Ref_Control(
    input  wire [3:0] opcode,
    input  wire [5:0] func,
    output wire RegDst,
    output wire Jump,
    output wire Branch,
    output wire MemRead,
    output wire MemtoReg,
    output reg  [3:0] ALUOp,
    output wire MemWrite,
    output wire ALUSrc,
    output wire RegWrite,
    output wire OpenPort
);
    assign RegDst = (opcode == 4'd15);
    assign Jump = (opcode == 4'd9 || opcode == 4'd10);
    assign Branch = (opcode == 4'd0 || opcode == 4'd1 || opcode == 4'd2 || opcode == 4'd3);
    assign MemRead = (opcode == 4'd7 || opcode == 4'd8);
    assign MemtoReg = (opcode == 4'd7);
    assign MemWrite = (opcode == 4'd8);
    assign ALUSrc = !(opcode == 4'd15 || opcode == 4'd0 || opcode == 4'd1);
    assign RegWrite = !(opcode == 4'd8 || opcode == 4'd0 || opcode == 4'd1 ||
                        opcode == 4'd2 || opcode == 4'd3 || opcode == 4'd9 || func == 6'd28);
    assign OpenPort = (opcode == 4'd15 && func == 6'd28);
    always @* begin
        if (opcode == 4'd15 && func < 6'd8) ALUOp = func[3:0];
        else if (opcode == 4'd4 || opcode == 4'd7 || opcode == 4'd8) ALUOp = 4'd0;
        else if (opcode == 4'd5) ALUOp = 4'd3;
        else if (opcode == 4'd6) ALUOp = 4'd8;
        else if (opcode == 4'd0) ALUOp = 4'd9;
        else if (opcode == 4'd1) ALUOp = 4'd10;
        else if (opcode == 4'd2) ALUOp = 4'd11;
        else if (opcode == 4'd3) ALUOp = 4'd12;
        else ALUOp = 4'd15;
    end
endmodule

module Ref_RF(
    input  wire        write,
    input  wire        clk,
    input  wire        reset_n,
    input  wire [1:0]  addr1,
    input  wire [1:0]  addr2,
    input  wire [1:0]  addr3,
    output wire [15:0] data1,
    output wire [15:0] data2,
    input  wire [15:0] data3
);
    reg [63:0] register;
    always @(posedge clk or negedge reset_n) begin
        if (!reset_n) register <= 64'd0;
        else if (write) register[16*addr3 +: 16] <= data3;
    end
    assign data1 = register[16*addr1 +: 16];
    assign data2 = register[16*addr2 +: 16];
endmodule

module Ref_ALU(
    input  wire signed [15:0] A,
    input  wire signed [15:0] B,
    input  wire [3:0] OP,
    output reg  [15:0] C,
    output wire bcond
);
    always @* begin
        case (OP)
            4'd0:  C = A + B;
            4'd1:  C = A - B;
            4'd2:  C = A & B;
            4'd3:  C = A | B;
            4'd4:  C = ~A;
            4'd5:  C = ~A + 16'd1;
            4'd6:  C = A << 1;
            4'd7:  C = A >>> 1;
            4'd8:  C = {B[7:0], 8'b0};
            4'd9:  C = A - B;
            4'd10: C = A - B;
            4'd11: C = A;
            4'd12: C = A;
            default: C = 16'bz;
        endcase
    end
    assign bcond = OP == 4'd9  ? (C != 16'd0) :
                   OP == 4'd10 ? (C == 16'd0) :
                   OP == 4'd11 ? (C > 16'd0)  :
                   OP == 4'd12 ? (C < 16'd0)  : 1'b0;
endmodule

module RefModule(
    output reg         readM,
    output reg  [15:0] address,
    inout  wire [15:0] data,
    input  wire        inputReady,
    input  wire        reset_n,
    input  wire        clk,
    output reg  [15:0] num_inst,
    output wire [15:0] output_port
);
    localparam [2:0] FETCH=3'd0, FETCH_WAIT=3'd1, EXEC=3'd2, MEM=3'd3, WB=3'd4;
    reg [2:0] state;
    reg [15:0] pc, instruction, data_reg;
    reg [15:0] bus_drive;
    reg bus_oe;
    reg halted;
    assign data = bus_oe ? bus_drive : 16'bz;

    wire [3:0] opcode = instruction[15:12];
    wire [1:0] rs = instruction[11:10];
    wire [1:0] rt = instruction[9:8];
    wire [1:0] rd = instruction[7:6];
    wire [5:0] func = instruction[5:0];
    wire [7:0] imm = instruction[7:0];
    wire [15:0] signimm = {{8{imm[7]}}, imm};

    wire ctrl_RegDst, ctrl_Jump, ctrl_Branch, ctrl_MemRead, ctrl_MemtoReg;
    wire [3:0] ctrl_ALUOp;
    wire ctrl_MemWrite, ctrl_ALUSrc, ctrl_RegWrite, ctrl_OpenPort;
    wire [15:0] rf_data1, rf_data2, alu_result;
    wire alu_bcond;
    wire [15:0] alu_b = ctrl_ALUSrc ? signimm : rf_data2;

    wire is_r = (opcode == 4'd15);
    wire is_jpr = is_r && (func == 6'd25);
    wire is_jrl = is_r && (func == 6'd26);
    wire is_hlt = is_r && (func == 6'd29);
    wire is_eni = is_r && (func == 6'd30);
    wire is_dsi = is_r && (func == 6'd31);
    wire is_rwd = is_r && (func == 6'd27);
    wire is_load = (opcode == 4'd7);
    wire is_store = (opcode == 4'd8);
    wire is_mem = is_load || is_store;
    wire branch_target_taken = ctrl_Branch && alu_bcond;
    wire [15:0] jump_target = {pc[15:12], instruction[11:0]};
    wire [15:0] branch_target = pc + signimm;
    wire [15:0] next_pc = (is_jpr || is_jrl) ? rf_data1 :
                          ctrl_Jump ? jump_target :
                          branch_target_taken ? branch_target : (pc + 16'd1);
    wire [1:0] wb_addr = (opcode == 4'd10) ? 2'd3 : (is_r ? rd : rt);
    wire [15:0] wb_data = (opcode == 4'd10 || is_jrl) ? (pc + 16'd1) :
                          is_rwd ? data : alu_result;
    wire effective_regwrite = ctrl_RegWrite && !(is_jpr || is_hlt || is_eni || is_dsi);

    reg rf_we;
    reg [1:0] rf_addr3;
    reg [15:0] rf_data3;
    always @* begin
        rf_we = 1'b0;
        rf_addr3 = wb_addr;
        rf_data3 = wb_data;
        if (state == EXEC && !is_mem && !halted && effective_regwrite) rf_we = 1'b1;
        if (state == WB && is_load) begin
            rf_we = 1'b1;
            rf_addr3 = rt;
            rf_data3 = data_reg;
        end
    end

    Ref_Control ctrl(.opcode(opcode), .func(func), .RegDst(ctrl_RegDst), .Jump(ctrl_Jump),
        .Branch(ctrl_Branch), .MemRead(ctrl_MemRead), .MemtoReg(ctrl_MemtoReg),
        .ALUOp(ctrl_ALUOp), .MemWrite(ctrl_MemWrite), .ALUSrc(ctrl_ALUSrc),
        .RegWrite(ctrl_RegWrite), .OpenPort(ctrl_OpenPort));
    Ref_RF rf(.write(rf_we), .clk(clk), .reset_n(reset_n), .addr1(rs), .addr2(rt),
        .addr3(rf_addr3), .data1(rf_data1), .data2(rf_data2), .data3(rf_data3));
    Ref_ALU alu(.A(rf_data1), .B(alu_b), .OP(ctrl_ALUOp), .C(alu_result), .bcond(alu_bcond));

    assign output_port = (state == EXEC && ctrl_OpenPort) ? rf_data1 : 16'bz;

    always @(posedge clk or negedge reset_n) begin
        if (!reset_n) begin
            state <= FETCH;
            pc <= 16'd0;
            instruction <= 16'd0;
            data_reg <= 16'd0;
            bus_drive <= 16'd0;
            bus_oe <= 1'b0;
            halted <= 1'b0;
            readM <= 1'b0;
            address <= 16'd0;
            num_inst <= 16'd0;
        end else if (!halted) begin
            case (state)
                FETCH: begin
                    readM <= 1'b1;
                    address <= pc;
                    bus_oe <= 1'b0;
                    state <= FETCH_WAIT;
                end
                FETCH_WAIT: begin
                    readM <= 1'b1;
                    address <= pc;
                    bus_oe <= 1'b0;
                    if (inputReady) begin
                        instruction <= data;
                        readM <= 1'b0;
                        address <= pc;
                        state <= EXEC;
                    end
                end
                EXEC: begin
                    bus_oe <= 1'b0;
                    if (is_mem) begin
                        address <= alu_result;
                        if (is_store) begin
                            bus_drive <= rf_data2;
                            bus_oe <= 1'b1;
                            readM <= 1'b0;
                        end else begin
                            readM <= 1'b1;
                        end
                        state <= MEM;
                    end else if (is_hlt) begin
                        num_inst <= num_inst + 16'd1;
                        readM <= 1'b0;
                        address <= pc;
                        halted <= 1'b1;
                        state <= FETCH;
                    end else begin
                        pc <= next_pc;
                        num_inst <= num_inst + 16'd1;
                        readM <= 1'b1;
                        address <= next_pc;
                        state <= FETCH_WAIT;
                    end
                end
                MEM: begin
                    if (inputReady) begin
                        if (is_store) begin
                            bus_oe <= 1'b0;
                            pc <= pc + 16'd1;
                            num_inst <= num_inst + 16'd1;
                            readM <= 1'b1;
                            address <= pc + 16'd1;
                            state <= FETCH_WAIT;
                        end else begin
                            data_reg <= data;
                            bus_oe <= 1'b0;
                            readM <= 1'b0;
                            address <= pc;
                            state <= WB;
                        end
                    end
                end
                WB: begin
                    pc <= pc + 16'd1;
                    num_inst <= num_inst + 16'd1;
                    readM <= 1'b1;
                    address <= pc + 16'd1;
                    state <= FETCH_WAIT;
                end
                default: state <= FETCH;
            endcase
        end
    end
endmodule
