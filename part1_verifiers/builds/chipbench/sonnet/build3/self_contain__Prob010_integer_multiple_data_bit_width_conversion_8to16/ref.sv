module RefModule (
    input  wire        clk,
    input  wire        rst_n,
    input  wire        valid_in,
    input  wire [7:0]  data_in,
    output reg         valid_out,
    output reg  [15:0] data_out
);
    reg [7:0] first;      // first byte of the pair
    reg       have_first; // first byte already received

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            first      <= 8'd0;
            have_first <= 1'b0;
            valid_out  <= 1'b0;
            data_out   <= 16'd0;
        end else begin
            valid_out <= 1'b0;
            if (valid_in) begin
                if (have_first) begin
                    data_out   <= {first, data_in};
                    valid_out  <= 1'b1;
                    have_first <= 1'b0;
                end else begin
                    first      <= data_in;
                    have_first <= 1'b1;
                end
            end
        end
    end
endmodule
