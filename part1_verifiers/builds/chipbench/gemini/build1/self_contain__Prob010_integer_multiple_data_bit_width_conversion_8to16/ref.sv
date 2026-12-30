module RefModule (
    input  logic        clk,
    input  logic        rst_n,
    input  logic        valid_in,
    input  logic [7:0]  data_in,
    output reg          valid_out,
    output reg   [15:0] data_out
);
    logic       have_first;
    logic [7:0] first_byte;

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            have_first <= 1'b0;
            first_byte <= 8'd0;
            valid_out  <= 1'b0;
            data_out   <= 16'd0;
        end else if (valid_in) begin
            if (!have_first) begin
                first_byte <= data_in;
                have_first <= 1'b1;
                valid_out  <= 1'b0;
            end else begin
                data_out   <= {first_byte, data_in};
                have_first <= 1'b0;
                valid_out  <= 1'b1;
            end
        end else begin
            valid_out <= 1'b0;
        end
    end
endmodule
