module RefModule #(parameter DATA_W = 8) (
    input clk,
    input rst_n,
    input [7:0] A,
    input [7:0] B,
    input vld_in,
    output reg [15:0] lcm_out,
    output reg [7:0] mcd_out,
    output reg vld_out
);
    localparam IDLE=0, CALC=1, FIN=2;
    reg [1:0] state;
    reg [7:0] ar, br, oa, ob;
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            state <= IDLE; ar <= 0; br <= 0; oa <= 0; ob <= 0;
            lcm_out <= 0; mcd_out <= 0; vld_out <= 0;
        end else begin
            vld_out <= 1'b0;
            case (state)
                IDLE: begin
                    if (vld_in) begin
                        ar <= A; br <= B; oa <= A; ob <= B; state <= CALC;
                    end
                end
                CALC: begin
                    if (ar == br) state <= FIN;
                    else if (ar > br) ar <= ar - br;
                    else br <= br - ar;
                end
                FIN: begin
                    mcd_out <= ar;
                    if (ar == 0) lcm_out <= 0;
                    else lcm_out <= (oa * ob) / ar;
                    vld_out <= 1'b1;
                    state <= IDLE;
                end
                default: state <= IDLE;
            endcase
        end
    end
endmodule
