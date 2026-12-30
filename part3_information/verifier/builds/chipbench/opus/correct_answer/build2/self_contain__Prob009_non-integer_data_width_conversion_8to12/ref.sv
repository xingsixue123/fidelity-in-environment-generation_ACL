module RefModule (
    input  wire        clk,
    input  wire        rst_n,
    input  wire        valid_in,
    input  wire [7:0]  data_in,
    output reg         valid_out,
    output reg  [11:0] data_out
);
    // Bit-stream gearbox: input bytes form one continuous bit stream (first byte = most
    // significant); every 12 stream bits form one output word (3 bytes -> 2 words).
    reg  [7:0]  pend;      // pending stream bits, right-aligned
    reg  [3:0]  fill;      // number of pending bits: 0, 8 or 4

    wire [15:0] stream = {pend, data_in};       // low fill+8 bits are meaningful
    wire [4:0]  total  = {1'b0, fill} + 5'd8;
    wire [4:0]  extra  = total - 5'd12;
    wire [15:0] window = stream >> extra;

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            valid_out <= 1'b0;
            data_out  <= 12'd0;
            pend      <= 8'd0;
            fill      <= 4'd0;
        end else begin
            valid_out <= 1'b0;
            if (valid_in) begin
                pend <= data_in;
                if (total >= 5'd12) begin
                    data_out  <= window[11:0];
                    valid_out <= 1'b1;
                    fill      <= extra[3:0];
                end else begin
                    fill      <= total[3:0];
                end
            end
        end
    end
endmodule
