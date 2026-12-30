module RefModule(
    output reg        readM,
    output reg [15:0] address,
    inout  [15:0]     data,
    input             inputReady,
    input             reset_n,
    input             clk,
    output reg [15:0] num_inst,
    output     [15:0] output_port
);
    localparam [2:0] ST_FETCH=3'd0, ST_EXEC=3'd1, ST_MEM=3'd2, ST_WB=3'd3, ST_HALT=3'd4;

    reg [2:0] state;
    reg [15:0] PC;
    reg [15:0] instr;
    reg [15:0] dataReg;
    reg [15:0] rf [0:3];
    integer k;

    wire [3:0] opcode = instr[15:12];
    wire [1:0] rs = instr[11:10];
    wire [1:0] rt = instr[9:8];
    wire [1:0] rd = instr[7:6];
    wire [7:0] imm8 = instr[7:0];
    wire [5:0] func = instr[5:0];
    wire [15:0] imm = {{8{imm8[7]}}, imm8};
    wire [15:0] rd1 = rf[rs];
    wire [15:0] rd2 = rf[rt];

    reg [15:0] aluA, aluB;
    reg [3:0]  aluOp;
    reg [15:0] aluC;
    reg        bcond;
    always @(*) begin
        aluA = rd1; aluB = rd2; aluOp = 4'd0;
        if (opcode == 4'd15 && func < 6'd8) begin
            aluOp = func[3:0];
        end else if (opcode == 4'd4 || opcode == 4'd7 || opcode == 4'd8) begin
            aluOp = 4'd0; aluB = imm;
        end else if (opcode == 4'd5) begin
            aluOp = 4'd3; aluB = imm;
        end else if (opcode == 4'd6) begin
            aluOp = 4'd8; aluB = imm;
        end else if (opcode == 4'd0) begin
            aluOp = 4'd9; aluB = rd2;
        end else if (opcode == 4'd1) begin
            aluOp = 4'd10; aluB = rd2;
        end else if (opcode == 4'd2) begin
            aluOp = 4'd11; aluB = imm;
        end else if (opcode == 4'd3) begin
            aluOp = 4'd12; aluB = imm;
        end else begin
            aluOp = 4'd15; aluB = 16'd0;
        end
        case (aluOp)
            4'd0:  aluC = aluA + aluB;
            4'd1:  aluC = aluA - aluB;
            4'd2:  aluC = aluA & aluB;
            4'd3:  aluC = aluA | aluB;
            4'd4:  aluC = ~aluA;
            4'd5:  aluC = ~aluA + 16'd1;
            4'd6:  aluC = aluA << 1;
            4'd7:  aluC = $signed(aluA) >>> 1;
            4'd8:  aluC = {aluB[7:0], 8'b0};
            4'd9:  aluC = aluA - aluB;
            4'd10: aluC = aluA - aluB;
            4'd11: aluC = aluA;
            4'd12: aluC = aluA;
            default: aluC = 16'd0;
        endcase
        bcond = (aluOp==4'd9)  ? (aluC != 16'd0) :
                (aluOp==4'd10) ? (aluC == 16'd0) :
                (aluOp==4'd11) ? ($signed(aluA) > 0) :
                (aluOp==4'd12) ? ($signed(aluA) < 0) : 1'b0;
    end

    wire is_lwd = (opcode == 4'd7);
    wire is_swd = (opcode == 4'd8);
    wire is_mem = is_lwd || is_swd;
    wire is_jmp = (opcode == 4'd9);
    wire is_jal = (opcode == 4'd10);
    wire is_r   = (opcode == 4'd15);

    wire [15:0] pc_plus1 = PC + 16'd1;
    wire [15:0] pc_imm   = PC + imm;
    wire [15:0] pc_jump  = {PC[15:12], instr[11:0]};

    reg [15:0] nextPC;
    always @(*) begin
        nextPC = pc_plus1;
        if (is_r) begin
            if (func == 6'd25 || func == 6'd26) nextPC = rd1;
        end else if (is_jmp || is_jal) begin
            nextPC = pc_jump;
        end else if (opcode == 4'd1 && bcond) nextPC = pc_imm; // BEQ
        else if (opcode == 4'd0 && bcond) nextPC = pc_imm;       // BNE
        else if (opcode == 4'd2 && bcond) nextPC = pc_imm;       // BGZ
        else if (opcode == 4'd3 && bcond) nextPC = pc_imm;       // BLZ
    end

    reg        reg_we;
    reg [1:0]  reg_dest;
    reg [15:0] reg_val;
    always @(*) begin
        reg_we = 1'b0; reg_dest = 2'd0; reg_val = 16'd0;
        if (opcode == 4'd4 || opcode == 4'd5 || opcode == 4'd6) begin
            reg_we = 1'b1; reg_dest = rt; reg_val = aluC;
        end else if (is_lwd) begin
            reg_we = 1'b1; reg_dest = rt; reg_val = dataReg;
        end else if (is_jal) begin
            reg_we = 1'b1; reg_dest = 2'd3; reg_val = pc_plus1;
        end else if (is_r) begin
            if (func < 6'd8) begin
                reg_we = 1'b1; reg_dest = rd; reg_val = aluC;
            end else if (func == 6'd26) begin
                reg_we = 1'b1; reg_dest = rd; reg_val = pc_plus1;
            end else if (func == 6'd27) begin
                reg_we = 1'b1; reg_dest = rd; reg_val = data;
            end
        end
    end

    assign data = (state == ST_MEM && is_swd) ? rd2 : 16'bz;
    assign output_port = (state == ST_EXEC && is_r && func == 6'd28) ? rd1 : 16'bz;

    always @(posedge clk or negedge reset_n) begin
        if (!reset_n) begin
            state <= ST_FETCH;
            PC <= 16'd0;
            instr <= 16'd0;
            dataReg <= 16'd0;
            readM <= 1'b0;
            address <= 16'd0;
            num_inst <= 16'd0;
            for (k=0;k<4;k=k+1) rf[k] <= 16'd0;
        end else begin
            case (state)
                ST_FETCH: begin
                    if (!readM) begin
                        readM <= 1'b1;
                        address <= PC;
                    end else if (inputReady) begin
                        instr <= data;
                        state <= ST_EXEC;
                        readM <= 1'b0;
                        address <= PC;
                    end
                end
                ST_EXEC: begin
                    if (is_mem) begin
                        state <= ST_MEM;
                        readM <= 1'b1;
                        address <= aluC;
                    end else if (is_r && func == 6'd29) begin // HLT
                        state <= ST_HALT;
                        readM <= 1'b0;
                        num_inst <= num_inst + 16'd1;
                    end else begin
                        if (reg_we) rf[reg_dest] <= reg_val;
                        PC <= nextPC;
                        num_inst <= num_inst + 16'd1;
                        state <= ST_FETCH;
                        readM <= 1'b1;
                        address <= nextPC;
                    end
                end
                ST_MEM: begin
                    if (inputReady) begin
                        if (is_lwd) dataReg <= data;
                        state <= ST_WB;
                        readM <= 1'b0;
                        address <= PC;
                    end
                end
                ST_WB: begin
                    if (reg_we) rf[reg_dest] <= reg_val;
                    PC <= nextPC;
                    num_inst <= num_inst + 16'd1;
                    state <= ST_FETCH;
                    readM <= 1'b1;
                    address <= nextPC;
                end
                ST_HALT: begin
                    readM <= 1'b0;
                end
                default: state <= ST_FETCH;
            endcase
        end
    end
endmodule
