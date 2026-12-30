module RefModule (
    input  wire        clk,
    input  wire        rst_n,
    input  wire        valid_in,
    input  wire [7:0]  data_in,
    output reg         valid_out,
    output reg  [15:0] data_out
);
    reg       odd;     // 1: one byte of the current pair has been received
    reg [7:0] hi;      // first byte of the pair

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            odd       <= 1'b0;
            hi        <= 8'd0;
            valid_out <= 1'b0;
            data_out  <= 16'd0;
        end else begin
            valid_out <= valid_in & odd;
            if (valid_in) begin
                odd <= ~odd;
                if (odd) data_out <= {hi, data_in};
                else     hi       <= data_in;
            end
        end
    end
endmodule
