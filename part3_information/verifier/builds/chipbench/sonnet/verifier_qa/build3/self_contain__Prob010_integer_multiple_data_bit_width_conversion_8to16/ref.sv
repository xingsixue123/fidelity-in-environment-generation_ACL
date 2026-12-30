module RefModule (
    input        clk,
    input        rst_n,
    input        valid_in,
    input  [7:0] data_in,
    output reg        valid_out,
    output reg [15:0] data_out
);
    // Two valid 8-bit inputs form one 16-bit word (first input in the high byte). The word and a
    // one-cycle valid_out are registered at the edge that samples the second input; data_out holds otherwise.
    reg       have_first;
    reg [7:0] first;

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            have_first <= 1'b0;
            first      <= 8'd0;
            valid_out  <= 1'b0;
            data_out   <= 16'd0;
        end else begin
            valid_out <= 1'b0;
            if (valid_in) begin
                if (!have_first) begin
                    first      <= data_in;
                    have_first <= 1'b1;
                end else begin
                    data_out   <= {first, data_in};
                    valid_out  <= 1'b1;
                    have_first <= 1'b0;
                end
            end
        end
    end
endmodule
