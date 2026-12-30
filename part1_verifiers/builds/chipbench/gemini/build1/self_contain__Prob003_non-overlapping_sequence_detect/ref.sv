module RefModule (
    input  logic clk,
    input  logic rst_n,
    input  logic data,
    output reg   match,
    output reg   not_match
);
    localparam logic [3:0] IDLE      = 4'd0;
    localparam logic [3:0] S1        = 4'd1;
    localparam logic [3:0] S2        = 4'd2;
    localparam logic [3:0] S3        = 4'd3;
    localparam logic [3:0] S4        = 4'd4;
    localparam logic [3:0] S5        = 4'd5;
    localparam logic [3:0] ST_MATCH  = 4'd6;
    localparam logic [3:0] E1        = 4'd7;
    localparam logic [3:0] E2        = 4'd8;
    localparam logic [3:0] E3        = 4'd9;
    localparam logic [3:0] E4        = 4'd10;
    localparam logic [3:0] E5        = 4'd11;
    localparam logic [3:0] ST_NMATCH = 4'd12;

    logic [3:0] state, next_state;

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n)
            state <= IDLE;
        else
            state <= next_state;
    end

    always @(*) begin
        case (state)
            IDLE, ST_MATCH, ST_NMATCH: next_state = (data == 1'b0) ? S1 : E1;
            S1:                        next_state = (data == 1'b1) ? S2 : E2;
            S2:                        next_state = (data == 1'b1) ? S3 : E3;
            S3:                        next_state = (data == 1'b1) ? S4 : E4;
            S4:                        next_state = (data == 1'b0) ? S5 : E5;
            S5:                        next_state = (data == 1'b0) ? ST_MATCH : ST_NMATCH;
            E1:                        next_state = E2;
            E2:                        next_state = E3;
            E3:                        next_state = E4;
            E4:                        next_state = E5;
            E5:                        next_state = ST_NMATCH;
            default:                   next_state = IDLE;
        endcase
    end

    always @(*) begin
        if (!rst_n) begin
            match     = 1'b0;
            not_match = 1'b0;
        end else begin
            match     = (state == ST_MATCH);
            not_match = (state == ST_NMATCH);
        end
    end
endmodule
