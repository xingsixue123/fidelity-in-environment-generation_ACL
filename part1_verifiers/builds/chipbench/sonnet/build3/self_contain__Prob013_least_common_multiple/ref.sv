// LCM / GCD unit, DATA_W = 8. Subtractive (Euclid) reduction, FSM IDLE -> CALC -> FINISH -> IDLE.
//  edge sampling vld_in (state IDLE):       a,b <= A,B ; state <= CALC
//  CALC edges:                              a==b ? state <= FINISH : (the larger one -= the smaller one)
//  FINISH edge:                             mcd_out <= a ; lcm_out <= (A*B)/a ; vld_out <= 1 (one cycle) ; state <= IDLE
module RefModule (
    input             clk,
    input             rst_n,
    input      [7:0]  A,
    input      [7:0]  B,
    input             vld_in,
    output reg [15:0] lcm_out,
    output reg [7:0]  mcd_out,
    output reg        vld_out
);
    localparam [1:0] IDLE = 2'd0, CALC = 2'd1, FINISH = 2'd2;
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
                IDLE: begin
                    if (vld_in) begin
                        a     <= A;
                        b     <= B;
                        prod  <= A * B;
                        state <= CALC;
                    end
                end
                CALC: begin
                    if (a == b)     state <= FINISH;
                    else if (a > b) a <= a - b;
                    else            b <= b - a;
                end
                FINISH: begin
                    mcd_out <= a;
                    lcm_out <= prod / a;
                    vld_out <= 1'b1;
                    state   <= IDLE;
                end
                default: state <= IDLE;
            endcase
        end
    end
endmodule
