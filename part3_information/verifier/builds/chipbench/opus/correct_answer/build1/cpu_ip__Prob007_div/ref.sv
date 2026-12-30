`timescale 1 ps/1 ps
`default_nettype wire

// Reference model: 32-bit restoring divider (one quotient bit per clock).
//  edge 0      : start_i=1 sampled while idle -> magnitudes of the operands are latched
//  edges 1..32 : 32 shift/subtract steps
//  edge 33     : signs applied using signed_div_i/opdata1_i/opdata2_i present at this edge
//  edge 34     : ready_o rises if start_i is still 1, otherwise the result is discarded
//  divisor 0   : edge 0 -> Z1, edge 1 -> Z2, edge 2 -> ready with result 0
//  annul_i     : cancels while iterating (edges 1..33)
//  READY       : held while start_i=1, back to idle on the first edge with start_i=0
//  rst         : synchronous, active high
module RefModule (
    input             clk,
    input             rst,
    input             signed_div_i,
    input      [31:0] opdata1_i,
    input      [31:0] opdata2_i,
    input             start_i,
    input             annul_i,
    output     [63:0] result_o,
    output            ready_o
);
    localparam [2:0] S_IDLE = 3'd0, S_RUN = 3'd1, S_FIX = 3'd2, S_RDY = 3'd3, S_Z1 = 3'd4, S_Z2 = 3'd5;

    reg [2:0]  state;
    reg [5:0]  step;
    reg [31:0] r_rem, r_quo, r_div;
    reg [63:0] r_res;

    wire [32:0] trial  = {r_rem, r_quo[31]};
    wire        fits   = (trial >= {1'b0, r_div});
    wire [32:0] reduced = trial - {1'b0, r_div};

    wire neg_q = signed_div_i & (opdata1_i[31] ^ opdata2_i[31]);
    wire neg_r = signed_div_i & opdata1_i[31];

    assign ready_o  = (state == S_RDY);
    assign result_o = (state == S_RDY) ? r_res : 64'd0;

    always @(posedge clk) begin
        if (rst) begin
            state <= S_IDLE;
            step  <= 6'd0;
            r_rem <= 32'd0; r_quo <= 32'd0; r_div <= 32'd0; r_res <= 64'd0;
        end else begin
            case (state)
                S_IDLE: if (start_i) begin
                    step  <= 6'd0;
                    r_rem <= 32'd0;
                    r_quo <= (signed_div_i && opdata1_i[31]) ? -opdata1_i : opdata1_i;
                    r_div <= (signed_div_i && opdata2_i[31]) ? -opdata2_i : opdata2_i;
                    r_res <= 64'd0;
                    state <= (opdata2_i == 32'd0) ? S_Z1 : S_RUN;
                end
                S_RUN: begin
                    if (annul_i)
                        state <= S_IDLE;
                    else if (step == 6'd32) begin
                        r_res <= {neg_r ? -r_rem : r_rem, neg_q ? -r_quo : r_quo};
                        state <= S_FIX;
                    end else begin
                        r_rem <= fits ? reduced[31:0] : trial[31:0];
                        r_quo <= {r_quo[30:0], fits};
                        step  <= step + 6'd1;
                    end
                end
                S_FIX:  state <= start_i ? S_RDY : S_IDLE;
                S_RDY:  if (!start_i) state <= S_IDLE;
                S_Z1:   state <= S_Z2;
                S_Z2:   state <= start_i ? S_RDY : S_IDLE;
                default: state <= S_IDLE;
            endcase
        end
    end
endmodule
