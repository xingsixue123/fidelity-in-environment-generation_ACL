`default_nettype wire

// Reference: subtractive Euclid, one subtraction per cycle.
//   edge e0 : vld_in sampled in IDLE -> operands latched, state RUN
//   RUN     : each cycle, if a==b -> FINISH, else larger <= larger - smaller
//   FINISH  : one dedicated cycle; at its end the results are latched and
//             vld_out is high for exactly the following cycle.
// Interpretation choices (see decision file):
//   * lcm_out / mcd_out are only defined while vld_out is high -> X otherwise.
//   * reset type is not specified: the core uses a synchronous reset and all
//     outputs are X from the falling edge of rst_n until the first rising clock
//     edge with rst_n low (accepts both synchronous and asynchronous resets).
module RefModule #(
    parameter DATA_W = 8
) (
    input                   clk,
    input                   rst_n,
    input  [DATA_W-1:0]     A,
    input  [DATA_W-1:0]     B,
    input                   vld_in,
    output [2*DATA_W-1:0]   lcm_out,
    output [DATA_W-1:0]     mcd_out,
    output                  vld_out
);
    localparam [1:0] S_IDLE = 2'd0, S_RUN = 2'd1, S_FIN = 2'd2;

    reg [1:0]          state;
    reg [DATA_W-1:0]   a_r, b_r;
    reg [2*DATA_W-1:0] prod_r;
    reg [2*DATA_W-1:0] lcm_r;
    reg [DATA_W-1:0]   mcd_r;
    reg                vld_r;
    reg                rst_pend = 1'b0;   // reset asserted, no clock edge seen yet

    always @(negedge rst_n) rst_pend <= 1'b1;

    always @(posedge clk) begin
        if (!rst_n) begin
            rst_pend <= 1'b0;
            state    <= S_IDLE;
            vld_r    <= 1'b0;
        end else begin
            vld_r <= 1'b0;
            case (state)
                S_IDLE: if (vld_in) begin
                    a_r    <= A;
                    b_r    <= B;
                    prod_r <= A * B;
                    state  <= S_RUN;
                end
                S_RUN: begin
                    if (a_r == b_r)     state <= S_FIN;
                    else if (a_r > b_r) a_r <= a_r - b_r;
                    else                b_r <= b_r - a_r;
                end
                S_FIN: begin
                    mcd_r <= a_r;
                    lcm_r <= prod_r / a_r;
                    vld_r <= 1'b1;
                    state <= S_IDLE;
                end
                default: state <= S_IDLE;
            endcase
        end
    end

    assign vld_out = rst_pend ? 1'bx : vld_r;
    assign mcd_out = (rst_pend || vld_r !== 1'b1) ? {DATA_W{1'bx}}     : mcd_r;
    assign lcm_out = (rst_pend || vld_r !== 1'b1) ? {2*DATA_W{1'bx}}   : lcm_r;
endmodule
