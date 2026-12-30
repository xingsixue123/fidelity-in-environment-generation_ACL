module RefModule #(
    parameter DATA_W = 8
)(
    input                     clk,
    input                     rst_n,
    input      [DATA_W-1:0]   A,
    input      [DATA_W-1:0]   B,
    input                     vld_in,
    output     [2*DATA_W-1:0] lcm_out,
    output     [DATA_W-1:0]   mcd_out,
    output                    vld_out
);
    localparam [1:0] IDLE = 2'd0, CALC = 2'd1, FINISH = 2'd2;

    reg [1:0]          state;
    reg [DATA_W-1:0]   a_r, b_r;
    reg [2*DATA_W-1:0] prod_r;
    reg [2*DATA_W-1:0] lcm_r;
    reg [DATA_W-1:0]   mcd_r;
    reg                vld_r;

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            state  <= IDLE;
            a_r    <= '0;
            b_r    <= '0;
            prod_r <= '0;
            lcm_r  <= '0;
            mcd_r  <= '0;
            vld_r  <= 1'b0;
        end else begin
            vld_r <= 1'b0;
            case (state)
                IDLE: if (vld_in) begin               // inputs are captured only here
                    a_r    <= A;
                    b_r    <= B;
                    prod_r <= A * B;
                    state  <= CALC;
                end
                CALC: begin                           // subtractive Euclid, one step per cycle
                    if (a_r == b_r || a_r == 0 || b_r == 0) state <= FINISH;
                    else if (a_r > b_r) a_r <= a_r - b_r;
                    else                b_r <= b_r - a_r;
                end
                FINISH: begin                         // dedicated Finish cycle: latch result, pulse vld_out
                    mcd_r  <= a_r | b_r;
                    lcm_r  <= ((a_r | b_r) == 0) ? '0 : prod_r / (a_r | b_r);
                    vld_r  <= 1'b1;
                    state  <= IDLE;
                end
                default: state <= IDLE;
            endcase
        end
    end

    // Sync vs async reset is not specified: from the falling edge of rst_n until the
    // first rising clock edge that samples rst_n low, all outputs are don't care.
    reg rst_clocked = 1'b0;
    always @(posedge clk or posedge rst_n)
        if (rst_n) rst_clocked <= 1'b0;
        else       rst_clocked <= 1'b1;
    wire dc = !rst_n && !rst_clocked;

    // lcm_out / mcd_out are only defined while vld_out is high.
    assign vld_out = dc ? 1'bx : vld_r;
    assign lcm_out = (!dc && vld_r) ? lcm_r : 'x;
    assign mcd_out = (!dc && vld_r) ? mcd_r : 'x;
endmodule
