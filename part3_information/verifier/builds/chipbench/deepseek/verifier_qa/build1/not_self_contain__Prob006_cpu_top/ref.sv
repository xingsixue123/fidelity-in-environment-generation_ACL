module RefModule(
    output readM,
    output [15:0] address,
    inout  [15:0] data,
    input  inputReady,
    input  reset_n,
    input  clk,
    output [15:0] num_inst,
    output [15:0] output_port
);
    localparam FETCH = 1'b0, EXEC = 1'b1;
    reg state;
    reg [15:0] pc, ir, num_inst_r;
    reg [15:0] rf [0:3];
    reg [15:0] alu_out, nextpc, wb_val;
    reg [1:0] dest;
    reg regwrite, is_wwd, is_swd;

    wire [3:0] op = ir[15:12];
    wire [1:0] rs = ir[11:10];
    wire [1:0] rt = ir[9:8];
    wire [1:0] rd = ir[7:6];
    wire [5:0] fn = ir[5:0];
    wire [7:0] imm = ir[7:0];
    wire [15:0] se_imm = {{8{imm[7]}}, imm};
    wire [15:0] d1 = rf[rs];
    wire [15:0] d2 = rf[rt];

    wire        dummy_regdst, dummy_jump, dummy_branch, dummy_memread;
    wire        dummy_memtoreg, dummy_memwrite, dummy_alusrc, dummy_regwrite, dummy_openport;
    wire [3:0]  dummy_aluop;
    wire [15:0] dummy_rf_d1, dummy_rf_d2, dummy_alu_c;
    wire        dummy_bcond;

    Control u_control (
        .opcode(op), .func(fn), .RegDst(dummy_regdst), .Jump(dummy_jump),
        .Branch(dummy_branch), .MemRead(dummy_memread), .MemtoReg(dummy_memtoreg),
        .ALUOp(dummy_aluop), .MemWrite(dummy_memwrite), .ALUSrc(dummy_alusrc),
        .RegWrite(dummy_regwrite), .OpenPort(dummy_openport)
    );
    RF u_rf (
        .write(dummy_regwrite), .clk(clk), .reset_n(reset_n),
        .addr1(rs), .addr2(rt), .addr3(dest),
        .data1(dummy_rf_d1), .data2(dummy_rf_d2), .data3(wb_val)
    );
    ALU u_alu (
        .A(d1), .B(d2), .OP(dummy_aluop), .C(dummy_alu_c), .bcond(dummy_bcond)
    );

    assign readM = reset_n && (state == FETCH);
    assign address = pc;
    assign num_inst = num_inst_r;
    assign output_port = (reset_n && (state == EXEC) && is_wwd) ? d1 : 16'bz;
    assign data = (reset_n && (state == EXEC) && is_swd) ? d2 : 16'bz;

    always @(*) begin
        alu_out = 16'd0; dest = rt; regwrite = 1'b0; nextpc = pc + 16'd1;
        is_wwd = 1'b0; is_swd = 1'b0; wb_val = alu_out;
        case (op)
            4'd4: begin // ADI
                alu_out = d1 + se_imm; dest = rt; regwrite = 1'b1; wb_val = alu_out;
            end
            4'd5: begin // ORI
                alu_out = d1 | se_imm; dest = rt; regwrite = 1'b1; wb_val = alu_out;
            end
            4'd6: begin // LHI
                alu_out = {imm, 8'b0}; dest = rt; regwrite = 1'b1; wb_val = alu_out;
            end
            4'd0: begin // BNE
                if (d1 != d2) nextpc = pc + se_imm;
            end
            4'd1: begin // BEQ
                if (d1 == d2) nextpc = pc + se_imm;
            end
            4'd9: begin // JMP
                nextpc = {pc[15:12], ir[11:0]};
            end
            4'd15: begin // R-type
                case (fn)
                    6'd0: alu_out = d1 + d2;
                    6'd1: alu_out = d1 - d2;
                    6'd2: alu_out = d1 & d2;
                    6'd3: alu_out = d1 | d2;
                    6'd4: alu_out = ~d1;
                    6'd5: alu_out = ~d1 + 16'd1;
                    6'd6: alu_out = d1 << 1;
                    6'd7: alu_out = $signed(d1) >>> 1;
                    6'd28: begin is_wwd = 1'b1; regwrite = 1'b0; end
                    default: begin alu_out = 16'd0; regwrite = 1'b0; end
                endcase
                if (fn < 6'd8) begin
                    dest = rd; regwrite = 1'b1; wb_val = alu_out;
                end
            end
            default: begin
            end
        endcase
    end

    integer i;
    initial begin
        pc = 16'd0; ir = 16'd0; num_inst_r = 16'd0; state = FETCH;
        for (i = 0; i < 4; i = i + 1) rf[i] = 16'd0;
    end

    always @(posedge clk or negedge reset_n) begin
        if (!reset_n) begin
            pc <= 16'd0;
            ir <= 16'd0;
            num_inst_r <= 16'd0;
            state <= FETCH;
            for (i = 0; i < 4; i = i + 1) rf[i] <= 16'd0;
        end else if (state == FETCH) begin
            if (inputReady) begin
                ir <= data;
                state <= EXEC;
            end
        end else begin
            if (regwrite) rf[dest] <= wb_val;
            pc <= nextpc;
            num_inst_r <= num_inst_r + 16'd1;
            state <= FETCH;
        end
    end
endmodule
