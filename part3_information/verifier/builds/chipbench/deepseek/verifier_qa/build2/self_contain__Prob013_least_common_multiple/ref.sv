module RefModule #(
    parameter DATA_W = 8
) (
    input  wire              clk,
    input  wire              rst_n,
    input  wire [DATA_W-1:0] A,
    input  wire [DATA_W-1:0] B,
    input  wire              vld_in,
    output reg  [2*DATA_W-1:0] lcm_out,
    output reg  [DATA_W-1:0]   mcd_out,
    output reg                 vld_out
);
    localparam [1:0] IDLE = 2'd0, LOOP = 2'd1, FINISH = 2'd2;
    reg [1:0] state;
    reg [DATA_W-1:0] a, b, oa, ob;

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            state <= IDLE;
            a <= {DATA_W{1'b0}};
            b <= {DATA_W{1'b0}};
            oa <= {DATA_W{1'b0}};
            ob <= {DATA_W{1'b0}};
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
                        oa <= A;
                        ob <= B;
                        state <= LOOP;
                    end
                end
                LOOP: begin
                    if (a == b)
                        state <= FINISH;
                    else if (a > b)
                        a <= a - b;
                    else
                        b <= b - a;
                end
                FINISH: begin
                    mcd_out <= a;
                    lcm_out <= ({{DATA_W{1'b0}}, oa} / {{DATA_W{1'b0}}, a}) * {{DATA_W{1'b0}}, ob};
                    vld_out <= 1'b1;
                    state <= IDLE;
                end
                default: state <= IDLE;
            endcase
        end
    end
endmodule
