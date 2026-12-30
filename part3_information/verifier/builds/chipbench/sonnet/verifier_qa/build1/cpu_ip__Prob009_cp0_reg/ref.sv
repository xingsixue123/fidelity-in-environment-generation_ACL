// Reference model: CP0 register file (COUNT 9, COMPARE 11, STATUS 12, CAUSE 13, EPC 14, PRId 15, CONFIG 16).
// Registers are clocked on posedge clk with a synchronous reset; data_o is combinational (0 while rst is high,
// unlisted read addresses keep the previous value).
module RefModule (
    input         clk,
    input         rst,
    input         we_i,
    input  [4:0]  waddr_i,
    input  [4:0]  raddr_i,
    input  [31:0] data_i,
    input  [31:0] excepttype_i,
    input  [5:0]  int_i,
    input  [31:0] current_inst_addr_i,
    input         is_in_delayslot_i,
    output reg [31:0] data_o,
    output reg [31:0] count_o,
    output reg [31:0] compare_o,
    output reg [31:0] status_o,
    output reg [31:0] cause_o,
    output reg [31:0] epc_o,
    output reg [31:0] config_o,
    output reg [31:0] prid_o,
    output reg        timer_int_o
);
    localparam [4:0] R_COUNT = 5'd9, R_COMPARE = 5'd11, R_STATUS = 5'd12, R_CAUSE = 5'd13,
                     R_EPC = 5'd14, R_PRID = 5'd15, R_CONFIG = 5'd16;

    // value loaded into EPC on an exception
    wire [31:0] epc_val = is_in_delayslot_i ? (current_inst_addr_i - 32'd4) : current_inst_addr_i;

    always @(posedge clk) begin
        if (rst) begin
            count_o     <= 32'd0;
            compare_o   <= 32'd0;
            status_o    <= 32'h10000000;
            cause_o     <= 32'd0;
            epc_o       <= 32'd0;
            config_o    <= 32'h00008000;
            prid_o      <= 32'h004C0102;
            timer_int_o <= 1'b0;
        end else begin
            count_o        <= count_o + 32'd1;
            cause_o[15:10] <= int_i;
            if (compare_o != 32'd0 && count_o == compare_o)
                timer_int_o <= 1'b1;

            if (we_i) begin
                case (waddr_i)
                    R_COUNT:   count_o <= data_i;
                    R_COMPARE: begin
                        compare_o   <= data_i;
                        timer_int_o <= 1'b0;
                    end
                    R_STATUS:  status_o <= data_i;
                    R_EPC:     epc_o    <= data_i;
                    R_CAUSE: begin
                        cause_o[9:8] <= data_i[9:8];
                        cause_o[22]  <= data_i[22];
                        cause_o[23]  <= data_i[23];
                    end
                    default: ;
                endcase
            end

            // exception / ERET update (wins over a simultaneous register write on the bits it touches)
            case (excepttype_i)
                32'h00000001: begin   // interrupt: always updates EPC / BD
                    epc_o         <= epc_val;
                    cause_o[31]   <= is_in_delayslot_i;
                    status_o[1]   <= 1'b1;
                    cause_o[6:2]  <= 5'd0;
                end
                32'h00000008: begin   // system call
                    if (!status_o[1]) begin
                        epc_o       <= epc_val;
                        cause_o[31] <= is_in_delayslot_i;
                    end
                    status_o[1]  <= 1'b1;
                    cause_o[6:2] <= 5'd8;
                end
                32'h0000000a: begin   // invalid instruction
                    if (!status_o[1]) begin
                        epc_o       <= epc_val;
                        cause_o[31] <= is_in_delayslot_i;
                    end
                    status_o[1]  <= 1'b1;
                    cause_o[6:2] <= 5'd10;
                end
                32'h0000000d: begin   // trap
                    if (!status_o[1]) begin
                        epc_o       <= epc_val;
                        cause_o[31] <= is_in_delayslot_i;
                    end
                    status_o[1]  <= 1'b1;
                    cause_o[6:2] <= 5'd13;
                end
                32'h0000000c: begin   // arithmetic overflow
                    if (!status_o[1]) begin
                        epc_o       <= epc_val;
                        cause_o[31] <= is_in_delayslot_i;
                    end
                    status_o[1]  <= 1'b1;
                    cause_o[6:2] <= 5'd12;
                end
                32'h0000000e: begin   // ERET
                    status_o[1] <= 1'b0;
                end
                default: ;
            endcase
        end
    end

    // combinational read port
    always @(*) begin
        if (rst) begin
            data_o = 32'd0;
        end else begin
            case (raddr_i)
                R_COUNT:   data_o = count_o;
                R_COMPARE: data_o = compare_o;
                R_STATUS:  data_o = status_o;
                R_CAUSE:   data_o = cause_o;
                R_EPC:     data_o = epc_o;
                R_PRID:    data_o = prid_o;
                R_CONFIG:  data_o = config_o;
                default: ;                       // unlisted address: keep previous value
            endcase
        end
    end
endmodule
