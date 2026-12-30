module RefModule(input clk, rst_n, valid_a, data_a,
    output logic ready_a, valid_b, output logic [5:0] data_b);
    logic [4:0] bits;
    logic [2:0] bit_count;
    always_ff @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            ready_a <= 0; valid_b <= 0; data_b <= 0; bits <= 0; bit_count <= 0;
        end else begin
            ready_a <= 1;
            if (valid_b) valid_b <= 0;
            if (ready_a && valid_a) begin
                if (bit_count == 5) begin
                    data_b <= {bits,data_a};
                    valid_b <= 1;
                    bit_count <= 0;
                end else begin
                    bits <= {bits[3:0],data_a};
                    bit_count <= bit_count + 1;
                end
            end
        end
    end
endmodule
