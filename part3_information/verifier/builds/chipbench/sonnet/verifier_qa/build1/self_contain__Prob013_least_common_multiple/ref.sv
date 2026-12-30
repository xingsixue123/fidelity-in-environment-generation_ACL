module RefModule (
    input             clk,
    input             rst_n,     // active low, asynchronous
    input      [7:0]  A,
    input      [7:0]  B,
    input             vld_in,
    output reg [15:0] lcm_out,
    output reg [7:0]  mcd_out,
    output reg        vld_out
);
    // Edge L (vld_in sampled in IDLE) loads the operands; every following edge does one subtraction until a==b;
    // the next edge detects the equality (-> FIN); the edge after that latches the results and pulses vld_out
    // for exactly one cycle.  A pair needing k subtractions gives vld_out on the (k+2)th edge after edge L.
    localparam [1:0] IDLE = 2'd0, CALC = 2'd1, FIN = 2'd2;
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
                    if (a == b)      state <= FIN;
                    else if (a > b)  a <= a - b;
                    else             b <= b - a;
                end
                FIN: begin
                    mcd_out <= a;
                    lcm_out <= (a == 8'd0) ? 16'd0 : (prod / a);
                    vld_out <= 1'b1;
                    state   <= IDLE;
                end
                default: state <= IDLE;
            endcase
        end
    end
endmodule
