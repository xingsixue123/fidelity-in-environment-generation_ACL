module RefModule #(
    parameter DATA_W = 8
) (
    input                       clk,
    input                       rst_n,
    input      [DATA_W-1:0]     A,
    input      [DATA_W-1:0]     B,
    input                       vld_in,
    output reg [2*DATA_W-1:0]   lcm_out,
    output reg [DATA_W-1:0]     mcd_out,
    output reg                  vld_out
);
    // Subtractive Euclid: x,y are reduced until equal, then one Finish cycle latches
    // the results and pulses vld_out for exactly one cycle.
    localparam [1:0] S_IDLE = 2'd0, S_CALC = 2'd1, S_FIN = 2'd2;

    reg [1:0]          state;
    reg [DATA_W-1:0]   x, y, a0, b0;

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            state   <= S_IDLE;
            x       <= {DATA_W{1'b0}};
            y       <= {DATA_W{1'b0}};
            a0      <= {DATA_W{1'b0}};
            b0      <= {DATA_W{1'b0}};
            lcm_out <= {2*DATA_W{1'b0}};
            mcd_out <= {DATA_W{1'b0}};
            vld_out <= 1'b0;
        end else begin
            vld_out <= 1'b0;
            case (state)
                S_IDLE: if (vld_in) begin
                    x <= A; y <= B; a0 <= A; b0 <= B;
                    state <= S_CALC;
                end
                S_CALC: begin
                    if (x == y || x == 0 || y == 0) state <= S_FIN;
                    else if (x > y)                 x <= x - y;
                    else                            y <= y - x;
                end
                S_FIN: begin
                    mcd_out <= (x == 0) ? y : x;
                    lcm_out <= ((x == 0) ? y : x) == 0 ? {2*DATA_W{1'b0}}
                             : (a0 / ((x == 0) ? y : x)) * b0;
                    vld_out <= 1'b1;
                    state   <= S_IDLE;
                end
                default: state <= S_IDLE;
            endcase
        end
    end
endmodule
