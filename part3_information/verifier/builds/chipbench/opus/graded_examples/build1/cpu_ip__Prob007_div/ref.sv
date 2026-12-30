module RefModule (
    input  wire        clk,
    input  wire        rst,
    input  wire        signed_div_i,
    input  wire [31:0] opdata1_i,
    input  wire [31:0] opdata2_i,
    input  wire        start_i,
    input  wire        annul_i,
    output wire [63:0] result_o,
    output wire        ready_o
);
    localparam [1:0] S_FREE = 2'b00, S_BYZERO = 2'b01, S_ON = 2'b10, S_END = 2'b11;

    reg  [1:0]  state;
    reg  [5:0]  cnt;
    reg  [64:0] dividend;
    reg  [31:0] divisor;
    reg  [63:0] result_r;
    reg         ready_r;
    reg         big_op1;     // |opdata1| >= 2^31 : quotient/remainder value is a don't-care
    reg         rst_q;       // rst sampled at the last rising edge
    reg  [31:0] temp_op1, temp_op2;

    wire [32:0] div_temp = {1'b0, dividend[63:32]} - {1'b0, divisor};

    always @(posedge clk) begin
        rst_q <= rst;
        if (rst) begin
            state    <= S_FREE;
            ready_r  <= 1'b0;
            result_r <= 64'd0;
            big_op1  <= 1'b0;
        end else begin
            case (state)
                S_FREE: begin
                    if (start_i && !annul_i) begin
                        if (opdata2_i == 32'd0) begin
                            state   <= S_BYZERO;
                            big_op1 <= 1'b0;
                        end else begin
                            state    <= S_ON;
                            cnt      <= 6'd0;
                            temp_op1 = (signed_div_i && opdata1_i[31]) ? (~opdata1_i + 32'd1) : opdata1_i;
                            temp_op2 = (signed_div_i && opdata2_i[31]) ? (~opdata2_i + 32'd1) : opdata2_i;
                            dividend <= {32'd0, temp_op1, 1'b0};
                            divisor  <= temp_op2;
                            big_op1  <= temp_op1[31];
                        end
                    end else begin
                        ready_r  <= 1'b0;
                        result_r <= 64'd0;
                    end
                end
                S_BYZERO: begin
                    dividend <= 65'd0;
                    state    <= S_END;
                end
                S_ON: begin
                    if (!annul_i) begin
                        if (cnt != 6'd32) begin
                            if (div_temp[32]) dividend <= {dividend[63:0], 1'b0};
                            else              dividend <= {div_temp[31:0], dividend[31:0], 1'b1};
                            cnt <= cnt + 6'd1;
                        end else begin
                            // signs follow the inputs at this edge (the one before ready rises)
                            if (signed_div_i && (opdata1_i[31] ^ opdata2_i[31]))
                                dividend[31:0] <= ~dividend[31:0] + 32'd1;
                            if (signed_div_i && opdata1_i[31])
                                dividend[64:33] <= ~dividend[64:33] + 32'd1;
                            state <= S_END;
                            cnt   <= 6'd0;
                        end
                    end else begin
                        state <= S_FREE;
                    end
                end
                S_END: begin
                    result_r <= {dividend[64:33], dividend[31:0]};
                    ready_r  <= 1'b1;
                    if (!start_i) begin
                        state    <= S_FREE;
                        ready_r  <= 1'b0;
                        result_r <= 64'd0;
                    end
                end
            endcase
        end
    end

    // Between the assertion of rst and the first rising edge that samples it, the outputs are
    // don't-care (synchronous and asynchronous reset implementations both accepted).
    wire rst_win = (rst === 1'b1) && (rst_q !== 1'b1);

    assign ready_o  = rst_win ? 1'bx : ready_r;
    assign result_o = rst_win ? {64{1'bx}} : ((ready_r === 1'b1 && big_op1) ? {64{1'bx}} : result_r);
endmodule
