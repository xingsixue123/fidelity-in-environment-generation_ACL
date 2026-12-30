`timescale 1ns/1ps

module RefModule #(parameter DATA_W = 8)(
    input clk,
    input rst_n,
    input [DATA_W-1:0] A,
    input [DATA_W-1:0] B,
    input vld_in,
    output reg [2*DATA_W-1:0] lcm_out,
    output reg [DATA_W-1:0] mcd_out,
    output reg vld_out
);
    localparam IDLE = 2'd0;
    localparam CALC = 2'd1;
    localparam FINISH = 2'd2;

    reg [1:0] state;
    reg [DATA_W-1:0] a, b, orig_a, orig_b, gcd_val;

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            state <= IDLE;
            a <= {DATA_W{1'b0}};
            b <= {DATA_W{1'b0}};
            orig_a <= {DATA_W{1'b0}};
            orig_b <= {DATA_W{1'b0}};
            gcd_val <= {DATA_W{1'b0}};
            lcm_out <= {(2*DATA_W){1'b0}};
            mcd_out <= {DATA_W{1'b0}};
            vld_out <= 1'b0;
        end else begin
            vld_out <= 1'b0;
            case (state)
                IDLE: begin
                    if (vld_in) begin
                        a <= A;
                        b <= B;
                        orig_a <= A;
                        orig_b <= B;
                        state <= CALC;
                    end
                end
                CALC: begin
                    if (a == b) begin
                        gcd_val <= a;
                        state <= FINISH;
                    end else if (a > b) begin
                        a <= a - b;
                    end else begin
                        b <= b - a;
                    end
                end
                FINISH: begin
                    mcd_out <= gcd_val;
                    lcm_out <= (({{DATA_W{1'b0}}, orig_a} / {{DATA_W{1'b0}}, gcd_val}) *
                                {{DATA_W{1'b0}}, orig_b});
                    vld_out <= 1'b1;
                    state <= IDLE;
                end
                default: state <= IDLE;
            endcase
        end
    end
endmodule
