`default_nettype wire
module RefModule #(
    parameter DATA_W = 8
)(
    input                         clk,
    input                         rst_n,
    input      [DATA_W-1:0]       A,
    input      [DATA_W-1:0]       B,
    input                         vld_in,
    output reg [DATA_W*2-1:0]     lcm_out,
    output reg [DATA_W-1:0]       mcd_out,
    output reg                    vld_out
);
    localparam [1:0] S_IDLE = 2'd0, S_CALC = 2'd1, S_FIN = 2'd2;
    reg [1:0]            state;
    reg [DATA_W-1:0]     a_r, b_r;
    reg [DATA_W*2-1:0]   prod;

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            state   <= S_IDLE;
            a_r     <= 0;
            b_r     <= 0;
            prod    <= 0;
            lcm_out <= 0;
            mcd_out <= 0;
            vld_out <= 1'b0;
        end else begin
            vld_out <= 1'b0;
            case (state)
                S_IDLE: if (vld_in) begin          // loading edge
                    a_r   <= A;
                    b_r   <= B;
                    prod  <= A * B;
                    state <= S_CALC;
                end
                S_CALC: begin                       // one subtraction per edge
                    if (a_r > b_r)      a_r <= a_r - b_r;
                    else if (b_r > a_r) b_r <= b_r - a_r;
                    else                state <= S_FIN;   // equality detected
                end
                default: begin                      // S_FIN: results + one-cycle vld_out
                    mcd_out <= a_r;
                    lcm_out <= prod / a_r;
                    vld_out <= 1'b1;
                    state   <= S_IDLE;
                end
            endcase
        end
    end
endmodule
