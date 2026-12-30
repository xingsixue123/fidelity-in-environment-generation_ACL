module RefModule (
    input         clk,
    input         rst_n,
    input  [7:0]  A,
    input  [7:0]  B,
    input         vld_in,
    output reg [15:0] lcm_out,
    output reg [7:0]  mcd_out,
    output reg        vld_out
);
    // idle: wait for vld_in (operands loaded on the accepting edge)
    // calc: one subtraction (larger minus smaller) per edge; on the first edge with a==b -> fin
    // fin : the Finish edge: results latched, vld_out high for exactly one cycle
    localparam IDLE = 2'd0, CALC = 2'd1, FIN = 2'd2;
    reg [1:0]  state;
    reg [7:0]  a, b;
    reg [15:0] prod;

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            state   <= IDLE;
            a       <= 8'd0;
            b       <= 8'd0;
            prod    <= 16'd0;
            lcm_out <= 16'd0;
            mcd_out <= 8'd0;
            vld_out <= 1'b0;
        end else begin
            vld_out <= 1'b0;
            case (state)
                IDLE: if (vld_in && A != 8'd0 && B != 8'd0) begin
                    a     <= A;
                    b     <= B;
                    prod  <= A * B;
                    state <= CALC;
                end
                CALC: begin
                    if (a == b)     state <= FIN;
                    else if (a > b) a <= a - b;
                    else            b <= b - a;
                end
                FIN: begin
                    lcm_out <= prod / a;
                    mcd_out <= a;
                    vld_out <= 1'b1;
                    state   <= IDLE;
                end
                default: state <= IDLE;
            endcase
        end
    end
endmodule
