// Reference model: 24-bit -> 128-bit data width converter (valid-only handshake)
// Written as a continuous bit-stream accumulator: every valid 24-bit input is appended
// (oldest bits first / most significant); as soon as 128 bits are pending, the oldest
// 128 bits are emitted (registered) with valid_out high for one cycle.
// 16 inputs = 384 bits = 3 outputs, produced on the 6th, 11th and 16th input.
module RefModule (
    input              clk,
    input              rst_n,
    input              valid_in,
    input      [23:0]  data_in,
    output reg         valid_out,
    output reg [127:0] data_out
);
    reg [255:0] pend;   // the low 'nb' bits are pending stream bits (oldest at bit nb-1)
    integer     nb;
    reg [255:0] t;
    reg [255:0] tt;
    integer     n;

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            valid_out <= 1'b0;
            data_out  <= 128'd0;
            pend      <= 256'd0;
            nb        <= 0;
        end else begin
            valid_out <= 1'b0;
            if (valid_in) begin
                t = (pend << 24) | {232'd0, data_in};
                n = nb + 24;
                if (n >= 128) begin
                    tt = t >> (n - 128);
                    data_out  <= tt[127:0];
                    valid_out <= 1'b1;
                    n = n - 128;
                    t = t & ((256'd1 << n) - 256'd1);
                end
                pend <= t;
                nb   <= n;
            end
        end
    end
endmodule
