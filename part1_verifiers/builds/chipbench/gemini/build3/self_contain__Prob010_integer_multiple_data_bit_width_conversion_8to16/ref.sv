module RefModule (
    input  wire        clk,
    input  wire        rst_n,
    input  wire        valid_in,
    input  wire [7:0]  data_in,
    output reg         valid_out,
    output reg  [15:0] data_out
);

    reg       cnt;
    reg [7:0] first_byte;

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            cnt        <= 1'b0;
            first_byte <= 8'd0;
            valid_out  <= 1'b0;
            data_out   <= 16'd0;
        end else if (valid_in) begin
            if (cnt == 1'b0) begin
                first_byte <= data_in;
                cnt        <= 1'b1;
                valid_out  <= 1'b0;
            end else begin
                data_out   <= {first_byte, data_in};
                cnt        <= 1'b0;
                valid_out  <= 1'b1;
            end
        end else begin
            valid_out <= 1'b0;
        end
    end

endmodule
