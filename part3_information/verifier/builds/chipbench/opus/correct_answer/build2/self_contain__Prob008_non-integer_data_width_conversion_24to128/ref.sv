module RefModule (
    input  wire         clk,
    input  wire         rst_n,
    input  wire         valid_in,
    input  wire [23:0]  data_in,
    output reg          valid_out,
    output reg [127:0]  data_out
);
    // Bit-stream gearbox: the input words form one continuous bit stream (first word = most
    // significant). Every 128 stream bits form one output word.
    reg  [127:0] pend;      // pending stream bits, right-aligned (only the low 'fill' bits are meaningful)
    reg  [6:0]   fill;      // number of pending bits (0..127)

    wire [151:0] stream = {pend, data_in};          // low fill+24 bits are meaningful
    wire [7:0]   total  = {1'b0, fill} + 8'd24;
    wire [7:0]   extra  = total - 8'd128;          // bits left over after a full word
    wire [151:0] window = stream >> extra;

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            valid_out <= 1'b0;
            data_out  <= 128'd0;
            pend      <= 128'd0;
            fill      <= 7'd0;
        end else begin
            valid_out <= 1'b0;
            if (valid_in) begin
                if (total >= 8'd128) begin
                    data_out  <= window[127:0];
                    valid_out <= 1'b1;
                    pend      <= stream[127:0];
                    fill      <= extra[6:0];
                end else begin
                    pend      <= stream[127:0];
                    fill      <= total[6:0];
                end
            end
        end
    end
endmodule
