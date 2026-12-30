module RefModule (
    input wire clk,
    input logic rst_n,
    input logic [7:0] data_in,
    input logic valid_a,
    input logic ready_b,
    output logic ready_a,
    output logic valid_b,
    output logic [9:0] data_out
);
    logic [1:0] count;
    logic [9:0] sum;
    logic [9:0] sum_next;
    logic       out_valid_next;
    logic [9:0] out_data_next;
    logic       busy;
    logic       consume;
    logic       busy_next;
    logic [1:0] count_next;
    logic       out_ready;
    logic       input_ready;

    always_comb begin
        input_ready = !busy || ready_b;
        consume = valid_a && input_ready;
        out_ready = busy && ready_b;
        count_next = count;
        sum_next = sum;
        out_valid_next = 0;
        out_data_next = data_out;
        busy_next = busy;
        if (consume) begin
            count_next = count + 1;
            if (count == 0) sum_next = data_in;
            else sum_next = sum + data_in;
            if (count == 3) begin
                out_valid_next = 1;
                out_data_next = (count == 0) ? data_in : sum + data_in;
            end
        end
        if (out_ready) begin
            busy_next = 0;
        end
    end
    always_ff @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            count <= 0;
            sum <= 0;
            busy <= 0;
            ready_a <= 0;
            valid_b <= 0;
            data_out <= 0;
        end else begin
            count <= count_next;
            sum <= sum_next;
            busy <= busy_next || (consume && count_next != 0);
            ready_a <= input_ready;
            valid_b <= consume && count == 3;
            data_out <= consume && count == 3 ? sum_next : data_out;
        end
    end
endmodule

