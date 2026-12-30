module RefModule (
    input wire clk,
    input logic rst_n,
    input logic valid_a,
    input logic data_a,
    output logic ready_a,
    output logic valid_b,
    output logic [5:0] data_b
);
    logic [2:0] bit_count;
    logic [5:0] shift;
    always_ff @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            bit_count <= 0;
            shift <= 0;
            valid_b <= 0;
            data_b <= 0;
            ready_a <= 0;
        end else begin
            ready_a <= 1;
            valid_b <= 0;
            if (valid_a && ready_a) begin
                shift[bit_count] <= data_a;
                bit_count <= bit_count + 1;
                if (bit_count == 5) begin
                    data_b <= {data_a, shift[4:0]};
                    valid_b <= 1;
                    bit_count <= 0;
                end
            end
        end
    end
endmodule

