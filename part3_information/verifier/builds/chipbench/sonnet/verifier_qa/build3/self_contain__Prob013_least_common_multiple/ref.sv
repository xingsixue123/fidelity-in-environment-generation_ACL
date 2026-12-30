module RefModule #(parameter DATA_W = 8) (
    input                    clk,
    input                    rst_n,      // active low, asynchronous
    input  [DATA_W-1:0]      A,
    input  [DATA_W-1:0]      B,
    input                    vld_in,
    output reg [2*DATA_W-1:0] lcm_out,
    output reg [DATA_W-1:0]   mcd_out,
    output reg                vld_out
);
    // Subtractive Euclid.  Timeline for a request accepted at edge L (state IDLE, vld_in = 1):
    //   L        : operands (and their product) are loaded, state -> CALC
    //   L+1..L+k : one subtraction per edge (k subtractions until the two registers are equal)
    //   L+k+1    : equality detected, state -> FINISH
    //   L+k+2    : results latched, vld_out = 1 for exactly one cycle (state -> IDLE)
    // Requests (vld_in) while the unit is not IDLE are ignored.
    localparam [1:0] IDLE = 2'd0, CALC = 2'd1, FINISH = 2'd2;
    reg [1:0]          state;
    reg [DATA_W-1:0]   a, b;
    reg [2*DATA_W-1:0] prod;

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            state   <= IDLE;
            a       <= {DATA_W{1'b0}};
            b       <= {DATA_W{1'b0}};
            prod    <= {2*DATA_W{1'b0}};
            lcm_out <= {2*DATA_W{1'b0}};
            mcd_out <= {DATA_W{1'b0}};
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
