// Reference model: 8-bit -> 12-bit data width converter (valid-only handshake).
// Continuous bit-stream accumulator: every valid byte is appended (oldest = most significant);
// whenever 12 bits are pending the oldest 12 bits are emitted (registered) with valid_out
// high for one cycle. Groups of three bytes give two outputs (on the 2nd and 3rd byte):
//   2nd: {first, second[7:4]}   3rd: {second[3:0], third}.
// Async active-low reset clears valid_out, data_out, the pending bits and the position.
module RefModule (
    input             clk,
    input             rst_n,
    input             valid_in,
    input      [7:0]  data_in,
    output reg        valid_out,
    output reg [11:0] data_out
);
    reg [31:0] pend;    // low 'nb' bits are pending stream bits (oldest at bit nb-1)
    integer    nb;
    reg [31:0] t;
    reg [31:0] tt;
    integer    n;

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            valid_out <= 1'b0;
            data_out  <= 12'd0;
            pend      <= 32'd0;
            nb        <= 0;
        end else begin
            valid_out <= 1'b0;
            if (valid_in) begin
                t = (pend << 8) | {24'd0, data_in};
                n = nb + 8;
                if (n >= 12) begin
                    tt = t >> (n - 12);
                    data_out  <= tt[11:0];
                    valid_out <= 1'b1;
                    n = n - 12;
                    t = t & ((32'd1 << n) - 32'd1);
                end
                pend <= t;
                nb   <= n;
            end
        end
    end
endmodule
